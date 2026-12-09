import sys
import types
import unittest
from unittest import mock

import pandas as pd

from app import main


def fake_download(tickers, **_):
    """Same column shape as yfinance 1.x with group_by="ticker": (ticker, field), even for one ticker."""
    index = pd.DatetimeIndex(["2026-12-03 15:58-05:00", "2026-12-03 15:59-05:00"])
    columns = pd.MultiIndex.from_product([tickers, ["Open", "Close"]])
    return pd.DataFrame([[1.0, 10.0] * len(tickers), [1.0, 11.25] * len(tickers)], index=index, columns=columns)


class QuotesTest(unittest.TestCase):
    def setUp(self):
        main._quote_cache.clear()
        self.calls = []

        def download(tickers, **kw):
            self.calls.append(tickers)
            return fake_download(tickers)

        patches = [mock.patch.dict(sys.modules, {"yfinance": types.SimpleNamespace(download=download)}),
                   mock.patch.object(main, "current_user", lambda conn, session: {"id": 1})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_single_ticker(self):
        out = main.quotes("NVDA", session=None)
        self.assertEqual(out["quotes"]["NVDA"]["price"], 11.25)

    def test_several_tickers(self):
        self.assertEqual(sorted(main.quotes("NVDA,XOM", session=None)["quotes"]), ["NVDA", "XOM"])

    def test_cache_keeps_other_keys(self):
        for tickers in ("NVDA", "XOM", "NVDA"):
            main.quotes(tickers, session=None)
        self.assertEqual(len(self.calls), 2)


if __name__ == "__main__":
    unittest.main()
