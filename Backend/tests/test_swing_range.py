"""Weekly swing range: calm vs wild stocks, short history, and a stray newer bar."""
import sqlite3
import unittest

import numpy as np
import pandas as pd
from fastapi import HTTPException

from app import swing_range


def prices(days: int = swing_range.NEED, stocks: int = 10) -> pd.DataFrame:
    """Random walks, from calm (S0) to wild (S9)."""
    rng = np.random.default_rng(0)
    moves = rng.standard_normal((days, stocks)) * np.linspace(0.005, 0.04, stocks)
    return pd.DataFrame(100 * np.exp(moves.cumsum(axis=0)),
                        index=[str(d.date()) for d in pd.bdate_range("2026-01-01", periods=days)],
                        columns=[f"S{i}" for i in range(stocks)])


def database(close: pd.DataFrame) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE prices (ticker TEXT, date TEXT, high REAL, low REAL, close REAL)")
    conn.executemany("INSERT INTO prices VALUES (?, ?, ?, ?, ?)",
                     [(t, d, c, c, c) for t in close for d, c in close[t].items()])
    return conn


class SwingRangeTest(unittest.TestCase):
    def test_short_history_gives_nothing(self):
        p = prices(swing_range.NEED - 1)
        self.assertIsNone(swing_range.ranges(p, p, p))

    def test_wild_stock_gets_a_wider_range(self):
        p = prices()
        out = swing_range.ranges(p, p, p)
        self.assertGreater(out.loc["S9", "down"], 3 * out.loc["S0", "down"])
        self.assertGreater(out.loc["S9", "up"], 3 * out.loc["S0", "up"])
        self.assertTrue((out["down"] > 0).all())

    def test_a_single_newer_bar_does_not_move_the_as_of_date(self):
        p = prices()
        conn = database(p)
        conn.execute("INSERT INTO prices VALUES ('S0', '2099-01-01', 1, 1, 1)")
        as_of, out = swing_range.load(conn)
        self.assertEqual(as_of, p.index[-1])
        self.assertEqual(len(out), 10)

    def test_endpoint_returns_prices_around_the_last_close(self):
        p = prices()
        conn = database(p)
        router = swing_range.build_router(lambda: conn, lambda *_: {"id": 1})
        get = router.routes[0].endpoint
        r = get("s0", session=None)
        self.assertLess(r["low"], p["S0"].iloc[-1])
        self.assertGreater(r["high"], p["S0"].iloc[-1])
        with self.assertRaises(HTTPException):
            get("NOPE", session=None)


if __name__ == "__main__":
    unittest.main()
