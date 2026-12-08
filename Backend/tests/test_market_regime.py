"""Calm / volatile market label: thresholds, hysteresis, and the endpoint."""
import unittest

from fastapi import HTTPException

from app import market_regime


def swings(x: float, days: int, start: float = 100.0) -> list[float]:
    """Closes that move +x, -x, +x ... each day (daily volatility about x)."""
    out, p = [], start
    for i in range(days):
        p *= 1 + (x if i % 2 == 0 else -x)
        out.append(p)
    return out


class ClassifyTest(unittest.TestCase):
    def test_too_few_closes(self):
        self.assertIsNone(market_regime.classify([100.0] * 20))

    def test_quiet_market_is_calm(self):
        self.assertEqual(market_regime.classify(swings(0.005, 60))["label"], "calm")

    def test_choppy_market_is_volatile(self):
        r = market_regime.classify(swings(0.02, 60))
        self.assertEqual(r["label"], "volatile")
        self.assertGreater(r["vol20"], market_regime.ENTER)

    def test_in_between_keeps_the_previous_label(self):
        mid = 0.012  # about 19% a year: between EXIT and ENTER
        after_volatile = swings(0.02, 30)
        after_volatile += [after_volatile[-1] * c / 100 for c in swings(mid, 40)]
        self.assertEqual(market_regime.classify(after_volatile)["label"], "volatile")
        after_calm = swings(0.005, 30)
        after_calm += [after_calm[-1] * c / 100 for c in swings(mid, 40)]
        self.assertEqual(market_regime.classify(after_calm)["label"], "calm")

    def test_volatile_returns_to_calm_below_exit(self):
        closes = swings(0.02, 30)
        closes += [closes[-1] * c / 100 for c in swings(0.005, 40)]
        self.assertEqual(market_regime.classify(closes)["label"], "calm")


class EndpointTest(unittest.TestCase):
    def setUp(self):
        market_regime._cache.clear()
        self.addCleanup(market_regime._cache.clear)
        self.addCleanup(setattr, market_regime, "FETCH", None)

    def test_returns_label_and_caches(self):
        calls = []

        def fake():
            calls.append(1)
            closes = swings(0.02, 60)
            return [f"2026-01-{i % 28 + 1:02d}" for i in range(60)], closes

        market_regime.FETCH = fake
        first = market_regime.market_regime()
        second = market_regime.market_regime()
        self.assertEqual(first["label"], "volatile")
        self.assertEqual(first["source"], "Yahoo Finance, SPY")
        self.assertEqual(len(calls), 1)
        self.assertEqual(first, second)

    def test_provider_failure_is_502(self):
        def boom():
            raise RuntimeError("down")

        market_regime.FETCH = boom
        with self.assertRaises(HTTPException) as ctx:
            market_regime.market_regime()
        self.assertEqual(ctx.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
