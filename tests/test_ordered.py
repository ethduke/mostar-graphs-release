"""Regression cases for the opt-in vertex-order selector."""
import random
import unittest
from unittest.mock import patch

import networkx as nx

from mostar_graphs import generate, measure, measure_with_method
from mostar_graphs import metrics


class OrderTests(unittest.TestCase):
    def test_same_graph_different_order(self):
        # Replace each vertex of the cube by 40 independent vertices.
        g = nx.lexicographic_product(nx.cubical_graph(), nx.empty_graph(40))
        ref = measure(g, method="bfs")
        order = list(g)
        random.Random(613).shuffle(order)
        h = nx.Graph()
        h.add_nodes_from(order)
        h.add_edges_from(g.edges)
        self.assertEqual(measure_with_method(g, method="ordered"), (ref, "cached"))
        self.assertEqual(measure_with_method(h, method="ordered"), (ref, "short"))
        self.assertEqual(list(h), order)
        self.assertEqual(measure_with_method(h), (ref, "cached"))
        self.assertEqual(measure_with_method(nx.relabel_nodes(h, lambda u: ("tag", u)),
                                             method="ordered"), (ref, "short"))

    def test_skips_sampling(self):
        for g in [nx.path_graph(19), nx.complete_graph(256), nx.star_graph(319),
                  generate(320, 16), nx.cycle_graph(16), nx.empty_graph(1)]:
            with patch.object(metrics, "_mixed_blocks", side_effect=AssertionError):
                self.assertEqual(measure(g, method="ordered"), measure(g, method="bfs"))

    def test_formula_rejection_preserves_correctness(self):
        g = nx.circulant_graph(258, range(1, 35))
        with patch.object(metrics, "_mixed_blocks", return_value=(100, 128)):
            self.assertEqual(measure_with_method(g, method="ordered"),
                             (measure(g, method="bfs"), "bfs"))

    def test_station(self):
        g = generate(260000, 4, diameter=11)
        self.assertEqual(measure_with_method(g, method="ordered"), (g.stats, "certificate"))
