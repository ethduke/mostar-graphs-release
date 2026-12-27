import json
import pickle
import shutil
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import networkx as nx

import mostar_graphs as mg
from mostar_graphs import packed


class SnapshotTests(unittest.TestCase):
    def test_snapshot(self):
        g = nx.path_graph(["a", (2,), 3, 8, "e"])
        g.edges["a", (2,)]["weight"] = 500
        expected = mg.measure(g)
        p = mg.pack(g)
        self.assertEqual((len(p), p.nbytes, p.number_of_edges()), (5, 16, 4))
        self.assertIs(p, mg.pack(p))
        self.assertEqual(pickle.loads(pickle.dumps(p)), p)
        g.clear()
        p.to_networkx().clear()
        for method in ("bfs", "short", "cached", "ordered"):
            self.assertEqual(mg.measure(p, method=method), expected)
        with self.assertRaises(AttributeError):
            p.n = 40

    def test_input(self):
        for bad in (nx.Graph(), nx.DiGraph([(0, 1)]), nx.MultiGraph([(0, 1)]),
                    nx.Graph([(1, 1)]), nx.empty_graph(10001)):
            with self.assertRaises(ValueError):
                mg.pack(bad)
        with self.assertRaises(ValueError):
            mg.measure(mg.generate(260000, 4, diameter=11), method="native")
        self.assertEqual(mg.measure(mg.pack(nx.empty_graph(1))), mg.Stats(1, 0, 0, 0))

    def test_no_compiler(self):
        g = nx.cycle_graph(7)
        p = mg.pack(g)
        with patch.object(packed, "_load", return_value=(None, "Unavailable")):
            self.assertEqual(mg.measure(p), mg.measure(g))
            with self.assertRaises(mg.NativeUnavailable):
                mg.measure(g, method="native")
        with patch.object(packed, "_load", side_effect=AssertionError):
            self.assertEqual(mg.measure(g), mg.measure(p, method="bfs"))


@unittest.skipUnless(sys.platform in ("linux", "darwin") and shutil.which("c++"), "C++17 required")
class ScoreTests(unittest.TestCase):
    def test_atlas(self):
        for g in nx.graph_atlas_g():
            if not g:
                continue
            if nx.is_connected(g):
                self.assertEqual(mg.measure(mg.pack(g), method="native"),
                                 mg.measure(g, method="bfs"))
            else:
                with self.assertRaises(ValueError):
                    mg.measure(mg.pack(g), method="native")

    def test_boundaries_and_general_bfs(self):
        for g in (nx.grid_2d_graph(8, 8), nx.cycle_graph(65), nx.path_graph(129),
                  nx.complete_bipartite_graph(64, 65), nx.star_graph(63),
                  mg.generate(256, 16), nx.complete_bipartite_graph(130, 130), nx.complete_graph(70)):
            ref = mg.measure(g, method="bfs")
            snapshot = mg.pack(g)
            self.assertEqual(mg.measure(g, method="native"), ref)
            self.assertEqual(mg.measure_with_method(snapshot), (ref, "native"))
            self.assertEqual(mg.mostar_index(snapshot), ref.mostar)
        self.assertEqual(mg.measure(mg.pack(nx.star_graph(9999))).mostar, 9999 * 9998)

    def test_reuse(self):
        g = mg.generate(320, 16)
        p = mg.pack(g)
        ref = mg.measure(g)
        g.clear()
        with patch.object(mg.PackedGraph, "to_networkx", side_effect=AssertionError):
            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(list(pool.map(mg.measure, [p]*12)), [ref]*12)

    def test_cli(self):
        output = subprocess.check_output(
            [sys.executable, "-m", "mostar_graphs.cli", "score", "--method", "native",
             "--show-method"], input=nx.to_graph6_bytes(nx.path_graph(5), header=False))
        self.assertEqual(json.loads(output), dict(n=5, edges=4, diameter=4, mostar=8, method="native"))
