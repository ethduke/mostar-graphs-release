import contextlib
import io
import json
import subprocess
import sys
import unittest
from collections import Counter
from unittest.mock import patch

import networkx as nx

import mostar_graphs as mg


class BenchmarkTests(unittest.TestCase):
    def test_census(self):
        totals = Counter()
        for G in mg.census():
            stats = mg.measure(G)
            self.assertEqual(stats, mg.measure(G, method="bfs"))
            self.assertEqual(stats.mostar, G.graph["mostar"])
            self.assertEqual(stats.diameter, G.graph["diameter"])
            totals[len(G)] += 1
        self.assertEqual([totals[n] for n in range(2, 11)],
                         [1, 1, 3, 5, 17, 44, 182, 730, 4032])
        self.assertEqual(len(list(mg.census(10, 8, 4))), 3)
        self.assertEqual(len(list(mg.census(8, 4))), 1)

    def test_matched(self):
        for name, expected in (("tiny", (4, 8)), ("cyclic", (16, 2910))):
            G, H = mg.pair(name)
            self.assertEqual(dict(G.degree), dict(H.degree))
            self.assertEqual((mg.mostar_index(G), mg.mostar_index(H)), expected)
            self.assertEqual(mg.measure(H), mg.measure(H, method="bfs"))
        self.assertEqual(len(mg.pair_metadata()["cyclic"]["positive_edges"]), 8)

    def test_verifier(self):
        with contextlib.redirect_stdout(io.StringIO()):
            mg.verify()
        with self.assertRaises(ValueError):
            mg.core_case(8)

    def test_cached_distances(self):
        from mostar_graphs._distances import distance_sums
        for G in (nx.path_graph(31), nx.cycle_graph(16), nx.complete_graph(33)):
            masks = [sum(1 << u for u in G[v]) for v in G]
            real = sum(1 << i for i in G if i % 3)
            expected = {v: sum(d for u, d in ds.items() if u % 3)
                        for v, ds in nx.all_pairs_shortest_path_length(G) if v % 3}
            self.assertEqual(dict(distance_sums(masks, real)), expected)

    def test_general_graphs_and_errors(self):
        for G in [nx.path_graph(9), nx.complete_graph(3), nx.cycle_graph(7)]:
            self.assertEqual(mg.measure(G), mg.measure(G, method="bfs"))
            with self.assertRaises(ValueError):
                mg.measure(G, method="short")
        self.assertEqual(mg.mostar_index(nx.path_graph(4)), 4)
        self.assertEqual(mg.measure(nx.empty_graph(1)), mg.Stats(1, 0, 0, 0))
        G = nx.relabel_nodes(nx.star_graph(8), {0: "hub"})
        self.assertEqual(mg.measure(G, method="short"), mg.Stats(9, 8, 2, 56))
        for G in [nx.Graph(), nx.Graph([(1, 1)]), nx.MultiGraph([(1, 2)]),
                  nx.DiGraph([(1, 2)]), nx.Graph([(1, 2), (3, 4)])]:
            with self.assertRaises(ValueError):
                mg.measure(G)


class GeneratorTests(unittest.TestCase):
    def witness(self, n, p, seed=0):
        G = mg.generate(n, p, seed=seed)
        self.assertTrue(nx.is_bipartite(G))
        stats = mg.measure(G, method="bfs")
        self.assertEqual((stats.n, stats.mostar, stats.diameter), (n, p, 4))
        return G

    def test_domain(self):
        for p in range(16):
            with self.assertRaises(ValueError):
                mg.generate(400, p)

    def test_cyclic(self):
        for n, p in [(256, 16), (258, 18), (260, 20), (262, 22),
                     (256, 32), (400, 50), (400, 16)]:
            self.witness(n, p)
        a = self.witness(320, 24, seed=6)
        b = mg.generate(320, 24, seed=6)
        c = mg.generate(320, 24, seed=7)
        self.assertTrue(nx.utils.graphs_equal(a, b))
        self.assertFalse(nx.utils.graphs_equal(a, c))

    def test_reject(self):
        for args in ((255, 16), (400, 52), (400, 17), (4, 4), (400, -2)):
            with self.assertRaises(ValueError):
                mg.generate(*args)
        with self.assertRaises(TypeError):
            mg.generate(256.0, 16)
        with self.assertRaises(ValueError):
            mg.generate(256, 16, attempts=0)
        with patch("mostar_graphs.generator.candidates", return_value=[nx.path_graph(4)]):
            with self.assertRaises(mg.GenerationError):
                mg.generate(256, 16)

    def test_cli(self):
        cmd = [sys.executable, "-m", "mostar_graphs.cli"]
        data = subprocess.check_output(cmd + ["generate", "256", "16"])
        result = json.loads(subprocess.check_output(cmd + ["score"], input=data))
        self.assertEqual((result["n"], result["mostar"], result["diameter"]), (256, 16, 4))


if __name__ == "__main__":
    unittest.main()
