"""Regression tests for ordinary H0 and H1 in radius units."""

import unittest
from math import inf

from demo_alpha import compute_persistence as circle_persistence
from demo_real_world import compute_persistence
from gui.alpha_engine import AlphaEngine


class PersistenceTests(unittest.TestCase):
    def check_intervals(self, weights, h0, h1):
        simplices = {}
        for simplex in weights:
            simplices.setdefault(len(simplex) - 1, []).append(simplex)
        for compute in (AlphaEngine.persistence, circle_persistence, compute_persistence):
            with self.subTest(implementation=compute.__module__):
                bars = compute(simplices, weights)
                self.assertCountEqual(bars[0], h0)
                self.assertCountEqual(bars[1], h1)

    def test_isolated_vertices(self):
        self.check_intervals({(0,): 0, (1,): 1}, [(0, inf), (1, inf)], [])

    def test_edge_merges_components(self):
        self.check_intervals({(0,): 0, (1,): 1, (0, 1): 4},
                             [(0, inf), (1, 2)], [])

    def test_triangle_before_and_after_filling(self):
        weights = {(0,): 0, (1,): 0, (2,): 0,
                   (0, 1): 1, (0, 2): 1, (1, 2): 4}
        h0 = [(0, inf), (0, 1), (0, 1)]
        self.check_intervals(weights, h0, [(2, inf)])
        weights[(0, 1, 2)] = 9
        self.check_intervals(weights, h0, [(2, 3)])


if __name__ == "__main__":
    unittest.main()
