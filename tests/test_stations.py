import json
import unittest

from mostar_graphs import GenerationError, StationGraph, generate, measure, measure_with_method, mostar_index
from mostar_graphs._stations import Tile, blocks


class StationTests(unittest.TestCase):
    def test_slot_bijection(self):
        # Every edge has one inverse slot even when one margin is zero.
        for h in range(1, 7):
            for k in range(1, 7):
                for f in range(1, h*k+1):
                    for r in range(h):
                        t = Tile(0, 0, f, r, k-1)
                        a = set()
                        for i in range(h):
                            start, length = t.span(i, h)
                            for z in range(start, start+length):
                                a.add((i, (t.c0+z) % k))
                        b = {(t.row_at(z, h), j) for j in range(k)
                             for z in range((j-t.c0) % k, f, k)}
                        self.assertEqual(a, b)
                        self.assertEqual(len(a), f)

    def test_bad_request(self):
        for n,p in ((260001,4), (260000,2), (260000,16), (100,6)):
            with self.assertRaises(ValueError):
                generate(n, p, diameter=11)
        with self.assertRaises(GenerationError):
            generate(10000, 4, diameter=11)

    def test_all_splits(self):
        for p in range(4, 15, 2):
            for n in [260000, 260002]:
                left, right = blocks(n, p, 0)
                self.assertEqual(sum(g.size for g in left[0]+left[1]+right[0]+right[1]),
                                 n-3402-3*(p//2))
                self.assertTrue(any(not a.channels & b.channels
                                    for a in left[0] for b in right[0]))
                self.assertTrue(all(a.channels & b.channels for a in left[1] for b in right[1]))
                for rows, cols, tiles in (left, right):
                    self.assertEqual(sum(t.count for t in tiles), sum(g.size*g.degree for g in rows))
                    self.assertEqual(sum(t.count for t in tiles), sum(g.size*g.degree for g in cols))
                    for j in range(25):
                        self.assertTrue(any(g.flag and (g.channels >> j & 1) for g in cols))

    def test_witness(self):
        g = generate(260000, 4, diameter=11)
        self.assertEqual((len(g), g.number_of_edges()), (260000, 4167801551))
        self.assertEqual(measure(g).diameter, 11)
        self.assertEqual(measure_with_method(g), (g.stats, "certificate"))
        with self.assertRaises(ValueError):
            measure(g, method="cached")
        self.assertEqual(mostar_index(g), 4)
        self.assertEqual(list(g.positive_edges()), [(3102,3103,2), (3406,3407,2)])
        a,b = next(iter(g._mixed))
        for i in (a,b):
            u = g._starts[i]
            actual = set(g.neighbors(u))
            self.assertEqual(len(actual), g.degree(u))
            self.assertEqual(actual, {v for v in g if g.has_edge(v, u)})
        data = g.to_json()
        self.assertEqual(StationGraph.from_json(data).to_json(), data)
        bad = json.loads(data)
        bad["blocks"][0][2][0][2] -= 1
        with self.assertRaises(GenerationError):
            StationGraph.from_json(json.dumps(bad))

    def test_odd_half(self):
        g = generate(260002, 14, diameter=11, seed=2)
        self.assertEqual((measure(g).diameter, mostar_index(g)), (11, 14))
        self.assertEqual([c for _,_,c in g.positive_edges()], [2]*7)
