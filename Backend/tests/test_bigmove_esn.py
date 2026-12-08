"""Run from Backend/:  .venv/bin/python -m unittest tests.test_bigmove_esn -v"""
import os
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from pipeline import bigmove_esn


def model(base=0.4, units=4):
    """A network whose linear layer is zero, so it always answers `base`."""
    return {
        "scale": np.float32(0.01), "base": np.float32(base),
        "reservoir": np.zeros((1, units, units), np.float32), "inputs": np.zeros((1, 2, units), np.float32),
        "mu": np.zeros((1, 2 * units), np.float32), "sd": np.ones((1, 2 * units), np.float32),
        "w": np.zeros((1, 2 * units), np.float32),
    }


def closes(days=80):
    index = pd.bdate_range("2025-01-01", periods=days)
    return pd.DataFrame({"AAA": np.linspace(100, 120, days), "BBB": np.linspace(50, 55, days)}, index=index)


class BlendTest(unittest.TestCase):
    def test_no_model_or_short_history_keeps_the_original(self):
        probs = {"AAA": 0.2}
        self.assertEqual(bigmove_esn.blend(probs, closes(), None), probs)
        self.assertEqual(bigmove_esn.blend(probs, closes(64), model()), probs)

    def test_network_changes_who_gets_which_chance_not_the_numbers(self):
        with patch.object(bigmove_esn, "predict", return_value=np.array([0.9, 0.1])):
            out = bigmove_esn.blend({"AAA": 0.2, "BBB": 0.6}, closes(), model())
        self.assertEqual(out, {"AAA": 0.6, "BBB": 0.2})

    def test_no_stock_is_shown_as_impossible(self):
        out = bigmove_esn.reshuffle(np.array([1.0, 2.0]), np.array([0.0, 0.4]))
        self.assertEqual(out.tolist(), [bigmove_esn.FLOOR, 0.4])

    def test_ticker_with_a_gap_or_unknown_keeps_the_original(self):
        c = closes()
        c.iloc[-10, 1] = np.nan
        with patch.object(bigmove_esn, "predict", return_value=np.array([0.9])):
            out = bigmove_esn.blend({"AAA": 0.2, "BBB": 0.6, "ZZZ": 0.1}, c, model())
        self.assertEqual(out, {"AAA": 0.2, "BBB": 0.6, "ZZZ": 0.1})


class ModelFileTest(unittest.TestCase):
    def test_missing_file_returns_none(self):
        self.assertIsNone(bigmove_esn.load(os.path.join(tempfile.gettempdir(), "no-such-esn.npz")))

    @unittest.skipUnless(os.path.isfile(bigmove_esn.MODEL_PATH), "model file not present")
    def test_shipped_file_gives_probabilities_and_rates_wild_stocks_higher(self):
        rng = np.random.default_rng(0)
        windows = np.stack([rng.normal(0, 0.005, 64), rng.normal(0, 0.05, 64)])
        calm, wild = bigmove_esn.predict(bigmove_esn.load(), windows)
        self.assertTrue(0 <= calm < wild <= 1)


if __name__ == "__main__":
    unittest.main()
