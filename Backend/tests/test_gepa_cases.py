"""Run from Backend/:  .venv/bin/python -m unittest tests.test_gepa_cases -v

Checks the GEPA experiment's case builder on synthetic prices: no future data in the input, correct labels,
time-ordered splits with gaps, hidden names and dates, repeatable sampling, and the shuffled-label control.
"""
import os
import re
import sqlite3
import tempfile
import unittest

import numpy as np
import pandas as pd

from experiments.gepa import cases as gc

N_DAYS = 430
N_TICKERS = 150


def synthetic(n_days=N_DAYS, n_tickers=N_TICKERS, seed=1) -> gc.Prices:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2023-01-02", periods=n_days).strftime("%Y-%m-%d")
    tickers = [f"QZ{chr(65 + k // 26)}{chr(65 + k % 26)}" for k in range(n_tickers)]
    start = rng.uniform(20, 400, n_tickers)
    steps = rng.normal(0.0004, rng.uniform(0.01, 0.03, n_tickers), (n_days, n_tickers))
    close = start * np.exp(np.cumsum(steps, axis=0))
    open_ = close * (1 + rng.normal(0, 0.004, close.shape))
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.01, close.shape))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.01, close.shape))
    volume = rng.uniform(1e5, 5e6, close.shape)
    make = lambda arr: pd.DataFrame(arr, index=dates, columns=tickers)  # noqa: E731
    return gc.Prices(make(open_), make(high), make(low), make(close), make(volume))


def copy_of(prices: gc.Prices) -> gc.Prices:
    return gc.Prices(*(getattr(prices, f).copy() for f in ("open", "high", "low", "close", "volume")))


class CaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prices = synthetic()
        cls.cases = gc.build_cases(cls.prices)
        cls.dates = list(cls.prices.close.index)

    # --- splits -----------------------------------------------------------------------------------

    def test_split_sizes_and_order(self):
        plan = gc.split_positions(gc.decision_positions(N_DAYS))
        self.assertEqual(len(plan["train"]), gc.TRAIN_WEEKS)
        self.assertEqual(len(plan["val"]), gc.VAL_WEEKS)
        self.assertGreater(len(plan["test"]), 0)
        for a, b in (("train", "val"), ("val", "test")):
            # one whole decision day is skipped, so no label window of one set touches the next set
            self.assertGreaterEqual(min(plan[b]) - max(plan[a]), 2 * gc.STEP)
            self.assertLess(max(plan[a]) + gc.HORIZON, min(plan[b]))

    def test_decision_days_are_a_full_window_apart_and_have_history(self):
        positions = gc.decision_positions(N_DAYS)
        self.assertEqual(positions[0], gc.BARS - 1)
        self.assertEqual({b - a for a, b in zip(positions, positions[1:])}, {gc.STEP})
        self.assertLess(positions[-1] + gc.HORIZON, N_DAYS)

    def test_case_counts_per_split(self):
        for split in gc.SPLITS:
            rows = [c for c in self.cases if c.split == split]
            weeks = {c.week for c in rows}
            self.assertEqual(len(rows), len(weeks) * gc.PER_WEEK[split])

    def test_dates_are_ordered_by_split(self):
        last = {s: max(c.decision_date for c in self.cases if c.split == s) for s in gc.SPLITS}
        first = {s: min(c.decision_date for c in self.cases if c.split == s) for s in gc.SPLITS}
        self.assertLess(last["train"], first["val"])
        self.assertLess(last["val"], first["test"])

    def test_p_subset_of_test(self):
        for week in {c.week for c in self.cases if c.split == "test"}:
            rows = [c for c in self.cases if c.split == "test" and c.week == week]
            self.assertEqual(sum(c.in_p_test for c in rows), gc.P_TEST_PER_WEEK)
        self.assertTrue(all(c.in_p_test for c in self.cases if c.split != "test"))

    def test_groups_hold_five_cases_of_one_week(self):
        groups = {}
        for c in self.cases:
            groups.setdefault(c.group, []).append(c)
        for rows in groups.values():
            self.assertLessEqual(len(rows), gc.GROUP_SIZE)
            self.assertEqual(len({(c.split, c.week) for c in rows}), 1)

    # --- labels -----------------------------------------------------------------------------------

    def test_label_matches_a_manual_calculation(self):
        case = next(c for c in self.cases if c.split == "val" and c.week == 3)
        i = self.dates.index(case.decision_date)
        ret = self.prices.close.iloc[i + gc.HORIZON] / self.prices.open.iloc[i + 1] - 1
        median = ret.median()
        self.assertAlmostEqual(case.excess_return, float(ret[case.ticker] - median), places=12)
        self.assertEqual(case.label_beat, int(ret[case.ticker] > median))
        cut = (ret - median).abs().quantile(1 - gc.BIG_SHARE)
        self.assertEqual(case.label_big, int(abs(ret[case.ticker] - median) > cut))

    def test_base_rates_over_a_whole_day(self):
        everything = gc.build_cases(self.prices, per_week={"train": N_TICKERS, "val": N_TICKERS, "test": N_TICKERS})
        beat = np.mean([c.label_beat for c in everything])
        big = np.mean([c.label_big for c in everything])
        self.assertAlmostEqual(beat, 0.5, delta=0.01)
        self.assertAlmostEqual(big, gc.BIG_SHARE, delta=0.01)

    # --- no future data ---------------------------------------------------------------------------

    def test_changing_the_future_does_not_change_the_input(self):
        pivot = next(c for c in self.cases if c.split == "train" and c.week == 10)
        i = self.dates.index(pivot.decision_date)
        changed = copy_of(self.prices)
        # everything from the second day after the decision on: the entry open (day i+1) stays, the exit
        # moves, with a different factor per ticker (one shared factor would cancel inside a return)
        factors = np.random.default_rng(5).uniform(0.7, 1.5, N_TICKERS)
        for name in ("open", "high", "low", "close"):
            getattr(changed, name).iloc[i + 2:] *= factors
        changed.volume.iloc[i + 1:] *= 3
        after = {c.id: c for c in gc.build_cases(changed)}
        checked = 0
        for c in self.cases:
            if c.decision_date > pivot.decision_date:
                continue
            twin = after[c.id]
            self.assertEqual(c.text, twin.text, c.id)
            self.assertEqual(c.features, twin.features, c.id)
            self.assertEqual((c.ticker, c.decision_date), (twin.ticker, twin.decision_date))
            if self.dates.index(c.decision_date) + gc.HORIZON <= i:
                self.assertEqual((c.label_beat, c.label_big), (twin.label_beat, twin.label_big), c.id)
            checked += 1
        self.assertGreater(checked, 100)
        # the cases on the pivot day itself do see a different outcome
        same_day = [(c, after[c.id]) for c in self.cases if c.decision_date == pivot.decision_date]
        self.assertTrue(any(abs(a.excess_return - b.excess_return) > 1e-9 for a, b in same_day))

    def test_a_past_bar_does_change_the_input(self):
        pivot = next(c for c in self.cases if c.split == "train" and c.week == 10)
        i = self.dates.index(pivot.decision_date)
        changed = copy_of(self.prices)
        changed.close.iloc[i - 3, :] *= 1.2
        twin = next(c for c in gc.build_cases(changed) if c.id == pivot.id)
        self.assertNotEqual(pivot.text, twin.text)

    # --- hidden names and dates -------------------------------------------------------------------

    def test_text_hides_ticker_dates_and_price_level(self):
        for c in self.cases:
            i = self.dates.index(c.decision_date)
            level = f"{float(self.prices.close.iloc[i][c.ticker]):.2f}"
            self.assertIsNone(re.search(r"\b" + re.escape(c.ticker) + r"\b", c.text))
            self.assertIsNone(re.search(r"\b(19|20)\d\d\b", c.text), c.id)
            self.assertIsNone(re.search(r"\d{4}-\d{2}-\d{2}", c.text))
            self.assertNotIn(level, c.text, c.id)
            self.assertNotRegex(c.text, r"(?i)\b(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b")

    def test_leak_check_finds_a_planted_ticker_and_date(self):
        self.assertEqual(gc.leaks(self.cases), [])
        planted = [gc.Case(**{**self.cases[0].__dict__, "text": self.cases[0].text + f"\nnews on {self.cases[0].ticker}"}),
                   gc.Case(**{**self.cases[1].__dict__, "text": self.cases[1].text + "\nas of 2025-03-05"}),
                   gc.Case(**{**self.cases[2].__dict__, "text": self.cases[2].text + "\nin 2026"})]
        self.assertEqual(gc.leaks(planted), [c.id for c in planted])

    def test_text_is_rebased_to_100(self):
        for c in self.cases[:50]:
            last = re.findall(r"day 0: ([\d.]+)", c.text)
            self.assertEqual(last, ["100.00"])

    def test_labels_and_returns_are_not_in_the_text(self):
        for c in self.cases[:50]:
            self.assertNotIn(f"{c.excess_return:.4f}", c.text)
            self.assertNotIn("label", c.text.lower())

    def test_metric_names(self):
        feats = self.cases[0].features
        self.assertIn("high_61d_gap", feats)
        self.assertNotIn("high_52w_gap", feats)
        self.assertNotIn("sma200", feats)
        self.assertIn("Price vs 61-day high", self.cases[0].text)
        self.assertFalse(any(k.startswith("_") or k == "close" for k in feats))

    # --- repeatable -------------------------------------------------------------------------------

    def test_same_seed_same_cases_other_seed_other_cases(self):
        again = gc.build_cases(self.prices)
        self.assertEqual([(c.id, c.ticker, c.label_beat) for c in self.cases],
                         [(c.id, c.ticker, c.label_beat) for c in again])
        other = gc.build_cases(self.prices, seed=7)
        self.assertNotEqual([c.ticker for c in self.cases], [c.ticker for c in other])

    # --- eligibility ------------------------------------------------------------------------------

    def test_a_ticker_with_a_gap_in_its_window_is_never_picked(self):
        broken = copy_of(self.prices)
        victim = broken.close.columns[0]
        broken.close.iloc[100, broken.close.columns.get_loc(victim)] = np.nan
        everyone = {"train": N_TICKERS, "val": N_TICKERS, "test": N_TICKERS}
        picked = [c for c in gc.build_cases(broken, per_week=everyone) if c.ticker == victim]
        self.assertGreater(len(picked), 50)
        for c in picked:
            i = self.dates.index(c.decision_date)
            self.assertNotIn(100, list(range(i - gc.BARS + 1, i + 2)) + [i + gc.HORIZON], c.id)

    def test_a_ticker_without_an_exit_price_is_never_picked(self):
        broken = copy_of(self.prices)
        victim = broken.close.columns[1]
        broken.close.iloc[N_DAYS - 1, broken.close.columns.get_loc(victim)] = np.nan
        everyone = {"train": N_TICKERS, "val": N_TICKERS, "test": N_TICKERS}
        for c in gc.build_cases(broken, per_week=everyone):
            if c.ticker == victim:
                self.assertNotEqual(self.dates.index(c.decision_date) + gc.HORIZON, N_DAYS - 1)

    def test_a_day_with_too_few_stocks_is_dropped(self):
        small = synthetic(n_tickers=gc.MIN_UNIVERSE - 1)
        self.assertEqual(gc.build_cases(small), [])

    # --- control C1 -------------------------------------------------------------------------------

    def test_shuffle_keeps_each_weeks_base_rate_and_changes_pairs(self):
        for field in ("label_beat", "label_big"):
            shuffled = gc.shuffled_labels(self.cases, field)
            self.assertEqual(set(shuffled), {c.id for c in self.cases})
            weeks = {}
            for c in self.cases:
                weeks.setdefault((c.split, c.week), []).append(c)
            moved = 0
            for rows in weeks.values():
                self.assertEqual(sorted(getattr(c, field) for c in rows), sorted(shuffled[c.id] for c in rows))
                moved += sum(getattr(c, field) != shuffled[c.id] for c in rows)
            self.assertGreater(moved, len(self.cases) * 0.2)
            self.assertEqual(shuffled, gc.shuffled_labels(self.cases, field))
            self.assertNotEqual(shuffled, gc.shuffled_labels(self.cases, field, seed=3))


class ToolTests(unittest.TestCase):
    """Tools 2 to 4 (big-move model, comparison with the median stock, market backdrop)."""

    @classmethod
    def setUpClass(cls):
        cls.prices = synthetic()
        cls.cases = gc.build_cases(cls.prices)

    def test_every_case_shows_all_four_tools(self):
        for c in self.cases:
            for header in ("Tool 1", "Tool 2", "Tool 3", "Tool 4"):
                self.assertIn(header, c.text, c.id)
            self.assertIsNotNone(c.tool_bigmove, c.id)
            self.assertTrue(0.0 <= c.tool_bigmove <= 1.0)

    def test_no_name_or_date_after_the_tools_were_added(self):
        self.assertEqual(gc.leaks(self.cases), [])

    def test_the_numeric_features_hold_no_tool_dicts(self):
        for c in self.cases[:20]:
            self.assertTrue(all(isinstance(v, (int, float)) for v in c.features.values()), c.id)

    def test_day_tools_match_a_hand_calculation(self):
        dates = pd.bdate_range("2024-01-01", periods=70).strftime("%Y-%m-%d")
        steady = np.full(70, 100.0)
        up = 100.0 * (1.01 ** np.arange(70))            # +1% a day
        down = 100.0 * (0.99 ** np.arange(70))          # -1% a day
        wide = pd.DataFrame({"AAA": steady, "BBB": up, "CCC": down}, index=dates)
        prices = gc.Prices(wide, wide, wide, wide, wide * 0 + 1e6)
        i = 65
        tools = gc.day_tools(prices, i, ["AAA", "BBB", "CCC"])
        r5 = {"AAA": 0.0, "BBB": 1.01 ** 5 - 1, "CCC": 0.99 ** 5 - 1}
        for name in r5:
            self.assertAlmostEqual(tools[name]["rel5"], r5[name] - 0.0, places=9)   # the median stock is flat
        self.assertAlmostEqual(tools["BBB"]["pct5"], 1.0)
        self.assertAlmostEqual(tools["CCC"]["pct5"], 1 / 3)
        self.assertAlmostEqual(tools["AAA"]["market"]["breadth5"], 1 / 3)           # only BBB rose
        self.assertAlmostEqual(tools["AAA"]["market"]["r5"], 0.0)
        self.assertNotIn("bigmove_p", tools["AAA"])                                  # no model scores were given
        self.assertNotIn("vol_ratio", tools["AAA"])                                  # a flat line has no volatility ratio

    def test_day_tools_ignore_the_future(self):
        i = 100
        names = list(self.prices.close.columns[:40])
        before = gc.day_tools(self.prices, i, names)
        later = copy_of(self.prices)
        for frame in (later.open, later.high, later.low, later.close, later.volume):
            frame.iloc[i + 1:] = frame.iloc[i + 1:] * 3.0
        self.assertEqual(before, gc.day_tools(later, i, names))

    def test_render_without_the_model_file_leaves_tool_2_out(self):
        tools = gc.day_tools(self.prices, 100, list(self.prices.close.columns[:40]))
        text = gc.render_tools(tools["QZAA"])
        self.assertNotIn("Tool 2", text)
        self.assertIn("Tool 3", text)
        self.assertIn("Tool 4", text)
        self.assertEqual(gc.render_tools({}), "")

    def test_score_all_agrees_with_score_on_the_last_day(self):
        from pipeline import bigmove
        bundle = bigmove.load_bundle()
        if bundle is None:
            self.skipTest("no big-move model file")
        everyone = bigmove.score_all(bundle, self.prices.close, self.prices.volume)
        last = everyone.xs(self.prices.close.index[-1], level=0)
        latest = bigmove.score(bundle, self.prices.close, self.prices.volume)
        self.assertEqual(set(last.index), set(latest))
        for ticker, p in latest.items():
            self.assertAlmostEqual(last[ticker], p, places=9)


def filings_of(rows: dict) -> dict:
    """{ticker: [(accepted UTC string, items)]} -> the frame shape `load_filings` returns."""
    out = {}
    for ticker, items in rows.items():
        frame = pd.DataFrame(items, columns=["accepted_at", "items"])
        frame["at"] = pd.to_datetime(frame["accepted_at"], utc=True).dt.tz_convert(gc.NY)
        out[ticker] = frame.sort_values("at")
    return out


class FilingToolTests(unittest.TestCase):
    """Tool 5: SEC 8-K filings known before the entry open."""

    DATES = list(pd.bdate_range("2023-01-02", periods=300).strftime("%Y-%m-%d"))

    def at(self, day):
        return self.DATES.index(day)

    def test_the_cutoff_is_0930_new_york_time_in_winter_and_in_summer(self):
        for entry_day, utc_open in (("2023-01-18", "14:30"), ("2023-07-12", "13:30")):
            i = self.at(entry_day) - 1
            h, m = map(int, utc_open.split(":"))
            before, after = f"{entry_day}T{h:02d}:{m - 1:02d}:00Z", f"{entry_day}T{h:02d}:{m + 1:02d}:00Z"
            tool = gc.filings_tool(filings_of({"AAA": [(before, "5.02"), (after, "8.01")]}), self.DATES, i, "AAA")
            self.assertEqual([r[2] for r in tool["recent"]], ["5.02"], entry_day)  # the later filing is not known yet
            self.assertIn("before the entry open", tool["recent"][0][0])

    def test_after_close_during_the_day_and_older_filings_get_the_right_label_and_order(self):
        i = self.at("2023-03-15")
        rows = [("2023-03-15T21:30:00Z", "2.02,9.01"),   # 17:30 New York, after the close
                ("2023-03-15T15:00:00Z", "7.01"),        # 11:00 New York, during the day
                ("2023-03-13T15:00:00Z", "5.02"),        # two trading days before
                ("2023-02-01T15:00:00Z", "8.01")]        # outside the 10-day window
        tool = gc.filings_tool(filings_of({"AAA": rows}), self.DATES, i, "AAA")
        self.assertEqual([r[2] for r in tool["recent"]], ["2.02,9.01", "7.01", "5.02"])
        self.assertIn("after the close", tool["recent"][0][0])
        self.assertEqual(tool["recent"][1][0], "during the decision day")
        self.assertEqual(tool["recent"][2][0], "2 trading days before the decision day")
        self.assertEqual(tool["last_earnings_days"], 0)

    def test_days_since_the_last_earnings_release_count_trading_days(self):
        i = self.at("2023-05-10")
        rows = [("2023-02-08T21:30:00Z", "2.02,9.01"), ("2023-05-03T15:00:00Z", "5.02")]
        tool = gc.filings_tool(filings_of({"AAA": rows}), self.DATES, i, "AAA")
        self.assertEqual(tool["last_earnings_days"], i - self.at("2023-02-08"))
        self.assertEqual(gc.filings_tool(filings_of({"AAA": [("2023-05-03T15:00:00Z", "5.02")]}), self.DATES, i, "AAA")["last_earnings_days"], None)

    def test_repeated_filings_of_one_type_are_one_line_with_a_count(self):
        i = self.at("2023-03-15")
        rows = [(f"2023-03-{d}T15:00:00Z", "8.01") for d in ("08", "09", "10", "13", "14")]
        tool = gc.filings_tool(filings_of({"AAA": rows}), self.DATES, i, "AAA")
        self.assertEqual(len(tool["recent"]), 1)
        self.assertEqual(tool["recent"][0][1], 5)
        self.assertIn("[5 filings of this type]", gc.render_filings(tool))

    def test_the_text_says_so_when_there_is_nothing_and_never_shows_a_date(self):
        i = self.at("2023-03-15")
        text = gc.render_filings(gc.filings_tool(filings_of({"AAA": []}), self.DATES, i, "AAA"))
        self.assertIn("No 8-K filings in the last 10 trading days", text)
        self.assertIn("none on record", text)
        busy = gc.render_filings(gc.filings_tool(filings_of({"AAA": [("2023-03-14T15:00:00Z", "2.02,9.01"), ("2023-03-13T15:00:00Z", "9.01")]}), self.DATES, i, "AAA"))
        self.assertIn("earnings release (2.02)", busy)
        self.assertIn("exhibits only (9.01)", busy)
        self.assertNotRegex(busy, gc._DATE_LIKE)

    def test_cases_get_tool_5_only_when_filings_are_given(self):
        prices = synthetic()
        filings = filings_of({t: [("2023-02-10T21:30:00Z", "2.02,9.01")] for t in prices.close.columns})
        with_5 = gc.build_cases(prices, filings=filings)
        without = gc.build_cases(prices)
        self.assertTrue(all("Tool 5" in c.text and c.tool_filings is not None for c in with_5))
        self.assertTrue(all("Tool 5" not in c.text and c.tool_filings is None for c in without))
        self.assertEqual(gc.leaks(with_5), [])
        self.assertEqual([c.id for c in with_5], [c.id for c in without])  # same cases either way


class LoadTests(unittest.TestCase):
    def test_load_prices_reads_a_sqlite_file_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "p.db")
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE prices (ticker TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, volume REAL)")
            conn.executemany("INSERT INTO prices VALUES (?,?,?,?,?,?,?)",
                             [(t, d, 1, 2, 0.5, 1.5, 100) for t in ("AAA", "BBB") for d in ("2024-01-02", "2024-01-03")])
            conn.commit()
            conn.close()
            prices = gc.load_prices(path)
            self.assertEqual(prices.close.shape, (2, 2))
            self.assertEqual(list(prices.close.columns), ["AAA", "BBB"])
            ro = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            with self.assertRaises(sqlite3.OperationalError):
                ro.execute("DELETE FROM prices")
            ro.close()


if __name__ == "__main__":
    unittest.main()
