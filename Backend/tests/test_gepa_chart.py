"""Run from Backend/: .venv/bin/python -m unittest tests.test_gepa_chart -v"""
import json
import os
import tempfile
import unittest

import numpy as np

from experiments.gepa import cases as gc
from experiments.gepa import chart as ch
from experiments.gepa import learn as ln
from tests.test_gepa_cases import synthetic
from tests.test_gepa_learn import write_db


def bar(o, h, lo, c):
    return {"open": o, "high": h, "low": lo, "close": c, "volume": 1000}


# price swings between a floor at 90 and a ceiling at 110, three times, and ends in the middle at 100
PATH = [100, 105, 110, 105, 100, 95, 90, 95] * 3 + [100]
BARS = [bar(p, p + 0.5, p - 0.5, p) for p in PATH]
METRICS = {"atr14": 2.0}


class ChartTests(unittest.TestCase):
    def test_finds_the_floor_and_ceiling_and_counts_the_turns(self):
        tool = ch.read_chart(BARS, METRICS)
        ceiling = next(lv for lv in tool["resistance"] if lv["price"] == 110.5)
        floor = next(lv for lv in tool["support"] if lv["price"] == 89.5)
        self.assertEqual((ceiling["turns"], floor["turns"]), (3, 3))
        self.assertTrue(all(lv["price"] > 100 for lv in tool["resistance"]))
        self.assertTrue(all(lv["price"] < 100 for lv in tool["support"]))
        self.assertIn("no clear trend", tool["trend"])
        self.assertIn("inside the previous", tool["breakout"])
        text = ch.render_chart(tool)
        self.assertIn("110.50 (+10.5%)", text)
        self.assertIn("89.50 (-10.5%)", text)

    def test_a_fast_fall_breaks_the_uptrend(self):
        rising = [base + step for base in (100, 105, 110, 115) for step in (0, 3, 6, 3, 0, -3, 0, 2)]
        bars = [bar(p, p + 0.5, p - 0.5, p) for p in rising]
        self.assertTrue(ch.read_chart(bars, METRICS)["trend"].startswith("uptrend ("))
        crash = bars + [bar(100, 100, 90, 90)]
        self.assertTrue(ch.read_chart(crash, METRICS)["trend"].startswith("uptrend BROKEN"))

    def test_moving_averages_and_crosses(self):
        steady = [float(p) for p in range(100, 360)]
        ma = ch.moving_averages(steady)
        self.assertEqual(dict((n, v) for n, v, _ in ma["averages"])["SMA 5"], 357.0)
        self.assertEqual(dict((n, v) for n, v, _ in ma["averages"])["SMA 200"], 259.5)
        self.assertIn("bullish", ma["order"])
        self.assertEqual(ma["crosses"], [])
        fallen = ch.moving_averages(steady[:-1] + [200.0])
        self.assertIn("price crossed below SMA 20 0 day(s) ago", fallen["crosses"])
        self.assertNotIn("SMA 200", [n for n, _, _ in ch.moving_averages(steady[:60])["averages"]])

    def test_oscillators_in_a_steady_rise(self):
        bars = [bar(p, p + 1, p - 1, p + 0.5) for p in range(100, 160)]
        o = ch.oscillators(bars)
        self.assertGreater(o["stoch_k"], 90)
        self.assertGreater(o["adx"], 25)
        self.assertGreater(o["plus_di"], o["minus_di"])
        self.assertIn("volume agrees", o["obv"])

    def test_breakout_and_candles(self):
        up = BARS[:-1] + [bar(100, 121, 99, 120)]
        self.assertIn("breakout", ch.read_chart(up, METRICS)["breakout"])
        self.assertEqual(ch.candle(bar(10, 10.2, 8.9, 9), bar(8.9, 10.6, 8.8, 10.5)), "bullish engulfing")
        self.assertEqual(ch.candle(bar(9, 10.2, 8.9, 10), bar(10.1, 10.2, 8.4, 8.5)), "bearish engulfing")
        self.assertIn("hammer", ch.candle(bar(10, 11, 9, 10.5), bar(10, 10.35, 8, 10.3)))
        self.assertIn("shooting star", ch.candle(bar(10, 11, 9, 10.5), bar(10, 12, 9.95, 10.3)))


class SetupTests(unittest.TestCase):
    @staticmethod
    def arrays(path, volume=None):
        c = np.array([float(p) for p in path])
        return c - 0.4, c + 0.5, c - 0.6, c, np.array(volume or [1000.0] * len(path))

    def test_bounce_at_a_floor_that_held_before(self):
        path = [100, 105, 110, 105, 100, 95, 90, 95] * 9 + [100, 105, 100, 96, 93, 91]
        o, h, lo, c, v = self.arrays(path)
        o[-1], lo[-1] = 90.0, 89.5                                    # dips to the old lows, closes up
        found = [s for s in ch.find_setups(o, h, lo, c, v) if s[0] == len(c) - 1]
        self.assertEqual([s[1] for s in found], ["bounce"])
        self.assertLess(found[0][2], 89.5)

    def test_breakout_needs_the_volume(self):
        path = [100, 101] * 40 + [106]
        loud = self.arrays(path, [1000.0] * 80 + [2000.0])
        self.assertEqual([s[1] for s in ch.find_setups(*loud) if s[0] == 80], ["breakout"])
        self.assertEqual([s for s in ch.find_setups(*self.arrays(path)) if s[0] == 80], [])

    def test_pullback_to_the_20_day_average(self):
        o, h, lo, c, v = self.arrays([100 + 0.5 * k for k in range(81)])
        lo[-1] = c[-20:].mean() - 0.1
        self.assertEqual([s[1] for s in ch.find_setups(o, h, lo, c, v) if s[0] == 80], ["pullback"])

    def test_a_signal_never_depends_on_later_days(self):
        prices = synthetic()
        t = prices.close.columns[0]
        arrays = [getattr(prices, k)[t].to_numpy(dtype=float) for k in ("open", "high", "low", "close", "volume")]
        full = ch.find_setups(*arrays)
        cut = len(arrays[0]) // 2
        self.assertEqual(ch.find_setups(*[a[:cut] for a in arrays]), [s for s in full if s[0] < cut])


class TradeTests(unittest.TestCase):
    @staticmethod
    def run_trade(after, stop=95.0):
        """61 flat days at 100, the signal on the last of them, then the given (open, high, low, close) days."""
        days = [(100, 100, 100, 100)] * 61 + after + [(100, 101, 99, 100)] * (gc.TRADE_DAYS - len(after) + 1)
        o, h, lo, c = (np.array([float(d[k]) for d in days]) for k in range(4))
        return gc.trade_outcome(o, h, lo, c, 60, stop)

    def test_target_is_twice_the_risk_and_stop_wins_a_tie(self):
        win = self.run_trade([(100, 102, 99, 101), (101, 111, 100, 109)])
        self.assertEqual((win["label_trade"], win["trade_exit"]), (1, "target"))
        self.assertAlmostEqual(win["trade_return"], 0.10 - gc.TRADE_COST)
        self.assertEqual(self.run_trade([(100, 109, 99, 108)])["trade_exit"], "time")    # 109 is below the 110 target
        loss = self.run_trade([(100, 101, 94, 96)])
        self.assertEqual((loss["label_trade"], loss["trade_exit"]), (0, "stop"))
        self.assertAlmostEqual(loss["trade_return"], -0.05 - gc.TRADE_COST)
        self.assertEqual(self.run_trade([(100, 112, 94, 100)])["trade_exit"], "stop")    # both on one day
        self.assertEqual(self.run_trade([(94, 96, 93, 95)]), {})                         # opened below the stop

    def test_top_third_shares_tied_places(self):
        self.assertAlmostEqual(ln.top_third([0.9, 0.5, 0.1], [0.03, 0.0, -0.03]), 0.03)
        flat = ln.top_third([0.2] * 6, [0.06, 0, 0, 0, 0, 0])
        self.assertAlmostEqual(flat, 0.01)                                               # all tied = the average of all

    def test_task_t_runs_end_to_end_and_reports_the_control_and_the_pass_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            db, out = write_db(tmp, synthetic()), os.path.join(tmp, "run")
            skill = os.path.join(os.path.dirname(ln.__file__), "ta_chart_skill.txt")
            ln.main(["--fake", "--task", "T", "--test-only", "--seed-file", skill, "--no-a0", "--no-balance",
                     "--test-n", "60", "--db", db, "--out", out])
            summary = json.load(open(os.path.join(out, "summary.json")))
            report = open(os.path.join(out, "report.txt")).read()
        self.assertIn("C5", summary["test"])
        self.assertIn("pick_minus_all", summary["test"])
        self.assertIn("pick_minus_formula", summary["test"])
        self.assertIn("PASS RULE", report)
        self.assertIn("Average return per trade", report)

    def test_the_question_and_feedback_use_the_trade(self):
        cases = gc.build_trade_cases(synthetic())
        train = ln.pick_sets(cases, "T", 0, 10, 10, balance=False)[0]
        self.assertTrue(train and all(c.label_trade is not None and "The trade to judge" in c.text and "Tool 6" in c.text
                                      for c in train))
        self.assertNotIn("Trade shape", train[0].text)                                   # one target only
        self.assertEqual(len({c.id for c in cases}), len(cases))
        text = ln.feedback("T", train[0], {"valid": True, "error": None}, 0.2, 0.9)
        self.assertIn("the trade made", text)
        self.assertIn("NEXT 10 trading days", ln.rn.TASKS["T"]["system"])
        self.assertIn("support and resistance", ln.reflection_template("T"))


if __name__ == "__main__":
    unittest.main()
