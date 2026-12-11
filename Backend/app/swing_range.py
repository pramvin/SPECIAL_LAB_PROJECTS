"""How far a stock usually swings in the next 5 trading days (a range, not a target or a direction).

Distance = the stock's own 20-day volatility x a multiplier learned from the last 26 weeks, separately
for five volatility groups, so that each side was touched in about 2 weeks out of 10.
Offline test (`.okf/experiments/trading-pipeline.md`): 2026, 500 stocks, down 20.7% / up 20.6% of weeks.
The constants below are the tested ones; changing them needs a new test.
"""
import threading
import time
from typing import Callable

import numpy as np
import pandas as pd
from fastapi import APIRouter, Cookie, HTTPException

from .dbcompat import table_names

VOL_DAYS = 20
AHEAD = 5          # trading days the range covers
WEEKS = 26         # past weekly samples the multipliers are learned from
QUANTILE = 0.8     # 1 - QUANTILE = how often each side is touched
NEED = WEEKS * AHEAD + VOL_DAYS + 1
CACHE_S = 3600


def _groups(scale: pd.Series) -> pd.Series:
    return np.ceil(scale.rank(pct=True) * 5).astype(int)


def ranges(close: pd.DataFrame, high: pd.DataFrame, low: pd.DataFrame) -> pd.DataFrame | None:
    """close/high/low: one column per ticker, one row per day (oldest first).
    Returns columns down, up (fractions) and close for the last day, or None if history is too short."""
    if len(close) < NEED:
        return None
    scale = close.pct_change(fill_method=None).rolling(VOL_DAYS).std() * np.sqrt(AHEAD)
    last = len(close) - 1
    samples = []
    for t in range(last - AHEAD, last - AHEAD * (WEEKS + 1), -AHEAD):  # outcomes all finished by `last`
        x = pd.DataFrame({
            "scale": scale.iloc[t],
            "down": (1 - low.iloc[t + 1:t + 1 + AHEAD].min() / close.iloc[t]).clip(lower=0),
            "up": (high.iloc[t + 1:t + 1 + AHEAD].max() / close.iloc[t] - 1).clip(lower=0),
        }).dropna()
        x = x[x["scale"] > 0]
        samples.append(x.assign(group=_groups(x["scale"])))
    past = pd.concat(samples)
    now = scale.iloc[last].dropna()
    now = now[now > 0]
    group = _groups(now)
    out = {side: now * group.map((past[side] / past["scale"]).groupby(past["group"]).quantile(QUANTILE))
           for side in ("down", "up")}
    return pd.DataFrame({**out, "close": close.iloc[last]}).dropna()


def load(conn) -> tuple[str, pd.DataFrame] | None:
    """(as-of date, ranges for every stock) from the stored daily prices."""
    if "prices" not in table_names(conn):
        return None
    # a few spare days, because the newest ones may be dropped below
    days = [r["date"] for r in conn.execute(
        "SELECT DISTINCT date FROM prices ORDER BY date DESC LIMIT ?", (NEED + 10,)).fetchall()]
    if not days:
        return None
    rows = conn.execute(
        "SELECT ticker, date, high, low, close FROM prices WHERE date >= ?", (days[-1],)).fetchall()
    frame = pd.DataFrame([(r["ticker"], r["date"], r["high"], r["low"], r["close"]) for r in rows],
                         columns=["ticker", "date", "high", "low", "close"])
    high, low, close = (frame.pivot(index="date", columns="ticker", values=c).sort_index()
                        for c in ("high", "low", "close"))
    # simulated trading can store a newer bar for a single stock: stop at the last day most stocks have
    count = close.notna().sum(axis=1)
    as_of = count[count >= count.max() / 2].index[-1]
    table = ranges(close.loc[:as_of], high.loc[:as_of], low.loc[:as_of])
    return None if table is None else (str(as_of), table)


def build_router(db: Callable, current_user: Callable) -> APIRouter:
    router = APIRouter(prefix="/api")
    lock = threading.Lock()
    cache: dict = {}

    @router.get("/swing-range/{ticker}")
    def swing_range(ticker: str, session: str | None = Cookie(default=None)):
        with db() as conn:
            current_user(conn, session)
            with lock:
                if not cache or time.time() - cache["at"] >= CACHE_S:
                    cache.update(at=time.time(), value=load(conn))
                value = cache["value"]
        t = ticker.strip().upper()
        if value is None or t not in value[1].index:
            raise HTTPException(404, "not enough price history")
        row = value[1].loc[t]
        down, up, close = float(row["down"]), float(row["up"]), float(row["close"])
        return {
            "ticker": t, "as_of": value[0], "days": AHEAD, "weeks": WEEKS,
            "down_pct": round(down * 100, 1), "up_pct": round(up * 100, 1),
            "low": round(close * (1 - down), 2), "high": round(close * (1 + up), 2),
        }

    return router
