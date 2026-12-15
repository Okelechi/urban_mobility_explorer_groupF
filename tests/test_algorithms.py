"""Checks the hand-written algorithms against Python's built-ins on random data."""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.algorithms import MinHeap, iqr_bounds, merge_sort, percentile, quickselect, top_k  # noqa: E402


class AlgorithmTests(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(7)

    def random_list(self):
        return [self.rng.randint(0, 50) for _ in range(self.rng.randint(1, 300))]

    def test_merge_sort_matches_sorted(self):
        for _ in range(200):
            values = self.random_list()
            self.assertEqual(merge_sort(values), sorted(values))
            self.assertEqual(merge_sort(values, reverse=True), sorted(values, reverse=True))

    def test_merge_sort_is_stable(self):
        pairs = [("a", 2), ("b", 1), ("c", 2), ("d", 1)]
        self.assertEqual(merge_sort(pairs, key=lambda p: p[1]),
                         [("b", 1), ("d", 1), ("a", 2), ("c", 2)])

    def test_heap_pops_in_order(self):
        heap = MinHeap()
        values = self.random_list()
        for v in values:
            heap.push(v, v)
        self.assertEqual([heap.pop()[0] for _ in values], sorted(values))
        with self.assertRaises(IndexError):
            heap.pop()

    def test_top_k(self):
        for _ in range(200):
            values = self.random_list()
            k = self.rng.randint(1, 15)
            self.assertEqual(top_k(values, k, key=lambda v: v), sorted(values, reverse=True)[:k])
        self.assertEqual(top_k([1, 2], 0, key=lambda v: v), [])

    def test_quickselect(self):
        for _ in range(300):
            values = self.random_list()
            k = self.rng.randrange(len(values))
            self.assertEqual(quickselect(values, k), sorted(values)[k])

    def test_quickselect_on_sorted_input_is_fast_enough(self):
        values = list(range(200000))
        self.assertEqual(quickselect(values, 100000), 100000)

    def test_percentile_and_iqr(self):
        values = list(range(101))
        self.assertEqual(percentile(values, 50), 50)
        q1, q3, low, high = iqr_bounds(values, 1.5)
        self.assertEqual((q1, q3, low, high), (25, 75, -50, 150))


if __name__ == "__main__":
    unittest.main()
