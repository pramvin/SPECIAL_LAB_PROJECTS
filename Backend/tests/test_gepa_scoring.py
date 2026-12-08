"""Run from Backend/:  .venv/bin/python -m unittest tests.test_gepa_scoring -v"""
import unittest
from types import SimpleNamespace

import numpy as np
from sklearn.metrics import roc_auc_score

from experiments.gepa import scoring as sc


class MetricTests(unittest.TestCase):
    def test_case_score(self):
        self.assertAlmostEqual(sc.case_score(1.0, 1), 1.0)
        self.assertAlmostEqual(sc.case_score(0.0, 1), 0.0)
        self.assertAlmostEqual(sc.case_score(0.5, 0), 0.75)

    def test_brier(self):
        self.assertAlmostEqual(sc.brier([0.5] * 4, [0, 1, 0, 1]), 0.25)
        self.assertAlmostEqual(sc.brier([1, 0], [1, 0]), 0.0)
        with self.assertRaises(ValueError):
            sc.brier([0.5], [1, 0])
        with self.assertRaises(ValueError):
            sc.brier([], [])

    def test_auc_known_cases(self):
        self.assertEqual(sc.auc([0.1, 0.2, 0.8, 0.9], [0, 0, 1, 1]), 1.0)
        self.assertEqual(sc.auc([0.9, 0.8, 0.2, 0.1], [0, 0, 1, 1]), 0.0)
        self.assertEqual(sc.auc([0.5, 0.5, 0.5, 0.5], [0, 1, 0, 1]), 0.5)
        self.assertTrue(np.isnan(sc.auc([0.1, 0.2], [1, 1])))

    def test_auc_matches_sklearn_including_ties(self):
        rng = np.random.default_rng(3)
        for _ in range(20):
            y = rng.integers(0, 2, 200)
            s = np.round(rng.normal(size=200) + 0.4 * y, 1)  # rounding creates many ties
            self.assertAlmostEqual(sc.auc(s, y), roc_auc_score(y, s), places=10)


class BootstrapTests(unittest.TestCase):
    def blocks(self, signal: float, weeks=24, per=40, seed=0):
        rng = np.random.default_rng(seed)
        out = {}
        for w in range(weeks):
            y = rng.integers(0, 2, per)
            out[("test", w)] = (rng.normal(size=per) + signal * y, y)
        return out

    def test_no_signal_interval_contains_one_half(self):
        res = sc.block_bootstrap(self.blocks(0.0), sc.auc, n_boot=300, seed=1)
        self.assertLess(res["lo"], 0.5)
        self.assertGreater(res["hi"], 0.5)

    def test_clear_signal_interval_excludes_one_half(self):
        res = sc.block_bootstrap(self.blocks(1.0), sc.auc, n_boot=300, seed=1)
        self.assertGreater(res["lo"], 0.5)
        self.assertGreater(res["point"], 0.7)

    def test_same_seed_same_interval(self):
        a = sc.block_bootstrap(self.blocks(0.3), sc.auc, n_boot=200, seed=4)
        b = sc.block_bootstrap(self.blocks(0.3), sc.auc, n_boot=200, seed=4)
        self.assertEqual(a, b)

    def test_paired_difference_of_two_arms(self):
        rng = np.random.default_rng(5)
        blocks = {}
        for w in range(24):
            y = rng.integers(0, 2, 40)
            good = np.clip(0.5 + 0.2 * (y - 0.5) + rng.normal(0, 0.1, 40), 0, 1)
            bad = np.full(40, 0.5)
            blocks[("test", w)] = (good, bad, y)
        diff = lambda a, b, y: sc.brier(b, y) - sc.brier(a, y)  # noqa: E731  (positive = a is better)
        res = sc.block_bootstrap(blocks, diff, n_boot=300, seed=2)
        self.assertGreater(res["lo"], 0.0)

    def test_blocks_are_resampled_whole(self):
        # every week is all-0 or all-1 labels with a score that equals the label: AUC is undefined inside a
        # block, but pooled over a draw it is 1.0 whenever the draw holds both kinds of week
        blocks = {("t", w): (np.full(5, float(w % 2)), np.full(5, w % 2)) for w in range(10)}
        res = sc.block_bootstrap(blocks, sc.auc, n_boot=100, seed=0)
        self.assertEqual((res["lo"], res["hi"]), (1.0, 1.0))
        self.assertEqual(res["draws"] + res["dropped"], 100)

    def test_needs_two_blocks(self):
        with self.assertRaises(ValueError):
            sc.block_bootstrap({("t", 0): (np.ones(3), np.ones(3))}, sc.auc)

    def test_by_week_groups_columns(self):
        cases = [SimpleNamespace(split="test", week=w) for w in (0, 0, 1)]
        blocks = sc.by_week(cases, [0.1, 0.2, 0.3], [0, 1, 1])
        self.assertEqual(set(blocks), {("test", 0), ("test", 1)})
        self.assertEqual(list(blocks[("test", 0)][0]), [0.1, 0.2])
        self.assertEqual(list(blocks[("test", 1)][1]), [1])


if __name__ == "__main__":
    unittest.main()
