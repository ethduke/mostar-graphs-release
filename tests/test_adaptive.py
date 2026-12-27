"""Selection must change only the execution path, never a graph invariant."""
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

import networkx as nx

import mostar_graphs as mg
from mostar_graphs import metrics


class AdaptiveTests(unittest.TestCase):
    def test_exact_against_networkx(self):
        # Includes graphs outside the short-distance domain and non-integer labels.
        for g in (nx.path_graph(19), nx.cycle_graph(17), nx.complete_graph(26),
                  nx.grid_2d_graph(5, 7), nx.complete_bipartite_graph(3, 18),
                  nx.star_graph(120), nx.path_graph(1)):
            ref = mg.measure(g, method="bfs")
            self.assertEqual(mg.measure(g), ref)
            self.assertEqual(mg.measure(g, method="cached"), ref)
            self.assertEqual(mg.mostar_index(g, method="cached"), ref.mostar)
        for g in nx.graph_atlas_g():
            if g and nx.is_connected(g):
                self.assertEqual(mg.measure(g, method="cached"), mg.measure(g, method="bfs"))

    def test_selection_and_fallback(self):
        cases = [(nx.path_graph(1), "trivial"), (nx.cycle_graph(9), "cached"),
                 (nx.cycle_graph(17), "bfs"), (nx.path_graph(28), "bfs"),
                 (nx.complete_bipartite_graph(128, 128), "cached"), (mg.generate(256, 16), "short"),
                 (nx.complete_bipartite_graph(126, 130), "short"), (nx.complete_bipartite_graph(120, 120), "short")]
        for g, expected in cases:
            g.graph.update(mostar=-1, family="irrelevant", diameter=-5)
            stats, route = mg.measure_with_method(g)
            self.assertEqual(route, expected)
            self.assertEqual(stats, mg.measure(g, method="bfs"))
        with self.assertRaises(ValueError):
            mg.measure(nx.path_graph(28), method="short")
        with self.assertRaises(ValueError):
            mg.measure(nx.star_graph(3), method="unknown")

    def test_thresholds(self):
        for n, m, expected in [(16, 15, "cached"), (17, 16, "short"),
                               (10000, 9999, "short"), (10001, 10000, "bfs"),
                               (10001, 10001**2 // 64, "short")]:
            self.assertEqual(metrics._choose(None, n, m), expected)
        self.assertEqual(metrics._choose(nx.cycle_graph(256), 256, 256), "short")

    def test_mutations_and_order(self):
        g = nx.complete_bipartite_graph(128, 128)
        self.assertEqual(mg.measure_with_method(g)[1], "cached")
        g.remove_edge(*next(iter(g.edges)))
        self.assertEqual(mg.measure(g, method="cached"), mg.measure(g, method="bfs"))
        self.assertEqual(mg.measure(g), mg.measure(g, method="bfs"))
        h = nx.relabel_nodes(g, {u: ("node", -u) for u in g})
        self.assertEqual(mg.measure(h, method="cached"), mg.measure(g))

    def test_avoid_racing(self):
        with patch.object(metrics, "_cached", side_effect=AssertionError):
            self.assertEqual(mg.measure(mg.generate(512, 16)).mostar, 16)
        g = nx.complete_bipartite_graph(128, 128)
        with patch.object(metrics, "_short", side_effect=AssertionError):
            self.assertEqual(mg.measure(g).mostar, 0)

    def test_invalid(self):
        for g in (nx.Graph(), nx.DiGraph([(0, 1)]), nx.MultiGraph([(0, 1)]),
                  nx.Graph([(0, 0)]), nx.empty_graph(2), nx.Graph([(0, 1), (2, 3)])):
            for method in ("auto", "cached"):
                with self.assertRaises(ValueError):
                    mg.measure(g, method=method)

    def test_cli(self):
        cmd = [sys.executable, "-m", "mostar_graphs.cli", "score"]
        buf = nx.to_graph6_bytes(nx.path_graph(6), header=False)
        plain = json.loads(subprocess.check_output(cmd, input=buf))
        self.assertNotIn("method", plain)
        verbose = json.loads(subprocess.check_output(
            cmd + ["--method", "cached", "--show-method"], input=buf))
        self.assertEqual(verbose.pop("method"), "cached")
        self.assertEqual(verbose, plain)
