import shutil
import sys
import unittest

import networkx as nx
import mostar_graphs as mg


@unittest.skipUnless(sys.platform in ("linux", "darwin") and shutil.which("c++"), "C++17 required")
class DispatchTests(unittest.TestCase):
    def check(self, g, route):
        expected = mg.measure(g, method="bfs")
        for x in (g, mg.pack(g)):
            self.assertEqual(mg.measure_native(x), (expected, route))
            self.assertEqual(mg.measure(x, method="native"), expected)

    def test_tree_cut_and_diameter(self):
        self.check(nx.empty_graph(1), "trivial")
        for g in [nx.path_graph(2), nx.star_graph(10), nx.balanced_tree(3, 4),
                  nx.path_graph(100)]:
            self.check(g, "tree")
        p = mg.pack(nx.path_graph(10000))
        self.assertEqual(mg.measure_native(p), (mg.Stats(10000, 9999, 9999, 49990000), "tree"))

    def test_fallback(self):
        # Even cycle with a tail. Eccentricity from 0 is four, diameter six.
        g = nx.cycle_graph(8)
        g.add_edges_from([(0, 8), (8, 9)])
        self.check(g, "bfs")
        self.check(nx.cycle_graph(7), "bfs")
        self.check(nx.cycle_graph(100), "bfs")
        self.check(nx.complete_graph(128), "clique")

    def test_shared_neighbors(self):
        for a, b in ((64, 65), (129, 127), (2, 170)):
            self.check(nx.complete_bipartite_graph(a, b), "biclique")
        self.check(nx.complete_bipartite_graph(128, 128), "biclique")
        for p in [16, 24]:
            self.check(mg.generate(256, p, seed=43), "shared_neighbors")

    def test_disconnected(self):
        for g in (nx.disjoint_union(nx.cycle_graph(4), nx.path_graph(3)),
                  nx.disjoint_union(nx.cycle_graph(4), nx.cycle_graph(3))):
            with self.assertRaises(ValueError):
                mg.measure_native(g)


class CensusGuardTests(unittest.TestCase):
    def test_four_is_exact_diameter_only(self):
        from unittest.mock import patch
        with patch("pathlib.Path.open", side_effect=AssertionError("unnecessary scan")):
            for p in range(1, 6):
                self.assertEqual(list(mg.census(p=p, diameter=4)), [])
        self.assertEqual(len(list(mg.census(p=4, diameter=3))), 2)
        self.assertEqual(len(list(mg.census(p=8, diameter=4))), 5)
        self.assertEqual(len(list(mg.census(p=0, diameter=4))), 1)


@unittest.skipUnless(sys.platform in ("linux", "darwin") and shutil.which("c++"), "C++17 required")
class StructuredTests(unittest.TestCase):
    def test_intervals(self):
        for s in [2, 3, 4, 5, 7, 8, 9, 17, 33, 65]:
            for d in sorted({2, max(2, s//2), max(2, s-1), s}):
                g = nx.empty_graph(2*s)
                g.add_edges_from((i, s+(i+j)%s) for i in range(s) for j in range(d))
                stats = mg.measure(g, method="bfs")
                route = "biclique" if d == s else "interval"
                self.assertEqual(mg.measure_native(g), (stats, route))
                # Alter iteration order without changing the graph.
                other = nx.empty_graph(list(range(0, 2*s, 2))+list(range(1, 2*s, 2)))
                other.add_edges_from(g.edges)
                self.assertEqual(mg.measure_native(other)[0], stats)
                if d < s:
                    g.remove_edge(0, s)
                    g.add_edge(0, s+d)
                    self.assertEqual(mg.measure_native(g)[0], mg.measure(g, method="bfs"))
                    self.assertNotEqual(mg.measure_native(g)[1], "interval")

    def test_medium_and_small_sides(self):
        for n in [127, 128, 129, 255, 256, 257, 511, 512, 513, 1023, 1024, 1025]:
            g = nx.wheel_graph(n)
            self.assertEqual(mg.measure_native(g)[0], mg.measure(g, method="bfs"))
        for a in [3, 6, 8, 9, 16]:
            g = nx.complete_bipartite_graph(a, 75)
            for u in range(a):
                g.remove_edges_from((u, v) for v in range(a+u, a+75, a))
            self.assertEqual(mg.measure_native(g), (mg.measure(g, method="bfs"), "shared_neighbors"))
        self.assertEqual(mg.measure_native(nx.complete_bipartite_graph(126, 130))[0],
                         mg.measure(nx.complete_bipartite_graph(126, 130), method="bfs"))

    def test_word_boundary(self):
        for n in (63, 64, 65):
            for g in [nx.path_graph(n), nx.cycle_graph(n), nx.complete_bipartite_graph(7, n-7),
                      nx.gnp_random_graph(n, .32, seed=43), nx.complete_graph(n)]:
                self.assertEqual(mg.measure_native(g)[0], mg.measure(g, method="bfs"))
        # Connected irregular graph with the same size as a biclique.
        g = nx.complete_bipartite_graph(7, 10)
        g.remove_edge(2, 9)
        g.add_edge(7, 8)
        self.assertEqual(mg.measure_native(g), (mg.measure(g, method="bfs"), "bfs"))

    def test_universal_neighbor(self):
        for a, b in [(6, 70), (70, 6), (33, 80)]:
            g = nx.complete_bipartite_graph(a, b)
            g.remove_edges_from((i % a, a+i) for i in range(b-1))
            self.assertEqual(mg.measure_native(g), (mg.measure(g, method="bfs"), "shared_neighbors"))

    def test_doubled_edges(self):
        from mostar_graphs.packed import _load
        fn, error = _load()
        self.assertIsNone(error)
        for g in [nx.cycle_graph(16), nx.complete_bipartite_graph(5, 5), nx.complete_graph(65)]:
            raw = mg.pack(g)._data
            for pair in [raw[:4], raw[2:4]+raw[:2], b'\xff'*4]:
                self.assertEqual(fn(len(g), len(raw), raw[:-4]+pair), -1)
