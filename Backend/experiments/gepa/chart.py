"""Tool 6 of the GEPA analyst: what a trader reads off the chart, computed from the daily open/high/low/close.

Support and resistance are the app's own `price_levels`; added here: how often price turned at each level, the trend
structure, a 20-day breakout, the last candle, moving averages and their crosses,
stochastic, ADX and on-balance volume (RSI, MACD, Bollinger, ATR and volume are already in Tool 1). Text only.

`find_setups` is what makes the trades of task T: three textbook buy signals (the thresholds are our own choice).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from agents.context import SWING_SIDE, price_levels

NOISE_ATR = 0.5     # a level closer than this many ATRs is inside one ordinary day's noise


MA_DAYS = (5, 10, 20, 50, 100, 200)
CROSS_DAYS = 10     # report a moving-average cross that happened this recently


def moving_averages(closes: list[float]) -> dict:
    """Averages today, their order, which way they slope and any recent cross. Longer ones need longer history."""
    s = pd.Series(closes, dtype="float64")
    sma = {n: s.rolling(n).mean() for n in MA_DAYS if len(s) >= n}
    rows = []
    for n, line in sma.items():
        slope = "" if pd.isna(line.iloc[-6:].iloc[0]) else ("rising" if line.iloc[-1] > line.iloc[-6] else "falling")
        rows.append((f"SMA {n}", float(line.iloc[-1]), slope))
    rows += [(f"EMA {n}", float(s.ewm(span=n, adjust=False).mean().iloc[-1]), "") for n in (20, 50) if len(s) >= n]

    order = "mixed"
    if all(n in sma for n in (5, 20, 50)):
        a, b, c = (sma[n].iloc[-1] for n in (5, 20, 50))
        if a > b > c:
            order = "bullish (SMA 5 above 20 above 50)"
        elif a < b < c:
            order = "bearish (SMA 5 below 20 below 50)"

    crosses = []
    for name, fast, slow in (("price", s, 20), ("SMA 5", sma.get(5), 20), ("SMA 20", sma.get(20), 50),
                             ("SMA 50", sma.get(50), 200)):
        if fast is None or slow not in sma:
            continue
        gap = (fast - sma[slow]).dropna().iloc[-CROSS_DAYS - 1:]
        above = gap.to_numpy() > 0
        flips = np.flatnonzero(above[1:] != above[:-1])
        if len(flips):
            way = "above" if above[-1] else "below"
            nick = (" (golden cross)" if above[-1] else " (death cross)") if name == "SMA 50" else ""
            crosses.append(f"{name} crossed {way} SMA {slow} {len(above) - 2 - flips[-1]} day(s) ago{nick}")
    return {"averages": rows, "order": order, "crosses": crosses}


def oscillators(bars: list[dict]) -> dict:
    """Stochastic 14/3, ADX 14 with +DI/-DI, and whether on-balance volume moved with the price over 20 days."""
    high, low, close, volume = (pd.Series([b[k] for b in bars], dtype="float64")
                                for k in ("high", "low", "close", "volume"))
    k = (close - low.rolling(14).min()) / (high.rolling(14).max() - low.rolling(14).min()) * 100
    up, down = high.diff(), -low.diff()
    wilder = lambda x: x.ewm(alpha=1 / 14, adjust=False).mean()  # noqa: E731
    true_range = pd.concat([high - low, (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
    plus = 100 * wilder(up.where((up > down) & (up > 0), 0.0)) / wilder(true_range)
    minus = 100 * wilder(down.where((down > up) & (down > 0), 0.0)) / wilder(true_range)
    adx = wilder(100 * (plus - minus).abs() / (plus + minus))
    obv = (np.sign(close.diff().fillna(0)) * volume).cumsum()
    price_up, obv_up = close.iloc[-1] > close.iloc[-21], obv.iloc[-1] > obv.iloc[-21]
    out = {"stoch_k": k.iloc[-1], "stoch_d": k.iloc[-3:].mean(), "adx": adx.iloc[-1],
           "plus_di": plus.iloc[-1], "minus_di": minus.iloc[-1]}
    out = {name: float(v) for name, v in out.items() if pd.notna(v)}
    word = lambda x: "up" if x else "down"  # noqa: E731
    out["obv"] = (f"price {word(price_up)}, on-balance volume {word(obv_up)} over 20 days: "
                  + ("volume agrees" if price_up == obv_up else "volume does NOT agree"))
    return out


def _swings(values: list[float], pick) -> list[float]:
    """Prices where the chart turned: the highest (`max`) or lowest (`min`) bar among its neighbours."""
    k = SWING_SIDE
    return [values[i] for i in range(k, len(values) - k) if values[i] == pick(values[i - k:i + k + 1])]


def candle(prev: dict, last: dict) -> str:
    o, h, lo, c = last["open"], last["high"], last["low"], last["close"]
    body, size = abs(c - o), h - lo
    upper, lower = h - max(o, c), min(o, c) - lo
    if prev["close"] < prev["open"] and c > o and o <= prev["close"] and c >= prev["open"]:
        return "bullish engulfing"
    if prev["close"] > prev["open"] and c < o and o >= prev["close"] and c <= prev["open"]:
        return "bearish engulfing"
    if size <= 0 or body <= 0.1 * size:
        return "doji (open and close almost equal)"
    if lower >= 2 * body and upper <= body:
        return "hammer shape (long lower wick: sellers were pushed back)"
    if upper >= 2 * body and lower <= body:
        return "shooting star shape (long upper wick: buyers were pushed back)"
    if h <= prev["high"] and lo >= prev["low"]:
        return "inside bar (within yesterday's range)"
    return "ordinary up day" if c > o else "ordinary down day"


SETUP_TEXT = {
    "bounce": "bounce at support (price fell to a level it turned at before and closed up above it)",
    "breakout": "breakout (first close above the 20-day high, on at least 1.5 times the usual volume)",
    "pullback": "pullback in an uptrend (first dip to the 20-day average, closed up above it)",
}


def find_setups(o, h, lo, c, v) -> list[tuple[int, str, float]]:
    """(day, signal, stop price) for every buy signal of one stock, from its full daily arrays.
    Day i uses bars up to and including i only. One signal a day: bounce before breakout before pullback."""
    n, k = len(c), SWING_SIDE
    prev = np.r_[np.nan, c[:-1]]
    true_range = np.fmax(h - lo, np.fmax(abs(h - prev), abs(lo - prev)))
    atr = pd.Series(true_range).rolling(14).mean().to_numpy()
    sma20, sma50 = (pd.Series(c).rolling(days).mean().to_numpy() for days in (20, 50))
    swing_lo = np.array([k <= j < n - k and lo[j] == lo[j - k:j + k + 1].min() for j in range(n)])
    swing_hi = np.array([k <= j < n - k and h[j] == h[j - k:j + k + 1].max() for j in range(n)])
    out = []
    for i in range(60, n):
        window = slice(i - 60, i + 1)
        if np.isnan(np.r_[o[window], h[window], lo[window], c[window], v[window]]).any() or not atr[i] > 0:
            continue
        a = atr[i]
        known = np.arange(i - 59, i - k + 1)  # a swing is only known k days after it happened
        floors = lo[known][swing_lo[known]]
        turns = np.r_[floors, h[known][swing_hi[known]]]
        level = next((x for x in sorted(floors, reverse=True)
                      if abs(lo[i] - x) <= 0.25 * a and c[i] > x and np.sum(abs(turns - x) <= NOISE_ATR * a) >= 2), None)
        high20 = h[i - 20:i].max()
        if level is not None and c[i] > o[i] and c[i - 5] > c[i]:
            out.append((i, "bounce", float(level - 0.5 * a)))
        elif (c[i] > high20 and v[i] >= 1.5 * v[i - 20:i].mean()
              and not any(c[j] > h[j - 20:j].max() for j in range(i - 5, i))):
            out.append((i, "breakout", float(high20 - 0.5 * a)))
        elif (c[i] > o[i] and c[i] > sma50[i] > sma50[i - 5] and sma20[i] > sma50[i] and lo[i] <= sma20[i] < c[i]
              and (lo[i - 5:i] > sma20[i - 5:i]).all()):
            out.append((i, "pullback", float(lo[i] - 0.25 * a)))
    return out


def read_chart(bars: list[dict], metrics: dict, history: list[float] | None = None) -> dict:
    """`bars`: oldest first, each with open/high/low/close/volume. `metrics`: what `compute_metrics` returns.
    `history`: a longer run of closes ending on the same day, for the long moving averages."""
    close, atr = bars[-1]["close"], metrics["atr14"]
    highs, lows = _swings([b["high"] for b in bars], max), _swings([b["low"] for b in bars], min)
    levels = price_levels(bars, dict(metrics, close=close))
    for side in levels.values():
        for level in side:
            level["turns"] = sum(abs(p - level["price"]) <= NOISE_ATR * atr for p in highs + lows)

    trend = "no clear trend (highs and lows disagree)"
    if len(highs) >= 2 and len(lows) >= 2:
        if highs[-1] > highs[-2] and lows[-1] > lows[-2]:
            trend = "uptrend (higher swing highs and higher swing lows)"
        elif highs[-1] < highs[-2] and lows[-1] < lows[-2]:
            trend = "downtrend (lower swing highs and lower swing lows)"
        # a fast move makes no new swing point for days, so check today's price against the last ones
        if trend.startswith("uptrend") and close < lows[-1]:
            trend = f"uptrend BROKEN: price has fallen below the last swing low ({lows[-1]:.2f})"
        elif trend.startswith("downtrend") and close > highs[-1]:
            trend = f"downtrend BROKEN: price has risen above the last swing high ({highs[-1]:.2f})"

    before = bars[-21:-1]
    breakout = "inside the previous 20-day range"
    if close > max(b["high"] for b in before):
        breakout = "closed ABOVE the previous 20-day high (breakout)"
    elif close < min(b["low"] for b in before):
        breakout = "closed BELOW the previous 20-day low (breakdown)"

    return {**levels, "trend": trend, "breakout": breakout, "candle": candle(bars[-2], bars[-1]),
            "atr": atr,
            **moving_averages(history or [b["close"] for b in bars]), **oscillators(bars)}


def render_chart(tool: dict, close: float = 100.0) -> str:
    def side(name: str) -> str:
        rows = [f"  {lv['price']:.2f} ({(lv['price'] / close - 1) * 100:+.1f}%), {lv['label']}, price turned near it "
                f"{lv['turns']} time(s)" for lv in tool[name]]
        return "\n".join(rows) or "  none in the last 60 days"

    lines = ["- Resistance above the price, nearest first:", side("resistance"),
             "- Support below the price, nearest first:", side("support"),
             f"- Trend structure: {tool['trend']}",
             f"- Breakout check: {tool['breakout']}",
             f"- Last candle: {tool['candle']}"]
    lines.append("- Moving averages:")
    for name, value, slope in tool["averages"]:
        where = "above" if close > value else "below"
        lines.append(f"  {name}: {value:.2f}, price is {abs(close / value - 1) * 100:.1f}% {where}"
                     + (f", line {slope}" if slope else ""))
    lines.append(f"- Moving average order: {tool['order']}")
    lines.append(f"- Recent crosses: {'; '.join(tool['crosses']) or 'none in the last 10 days'}")
    if "stoch_k" in tool:
        lines.append(f"- Stochastic 14/3: %K {tool['stoch_k']:.0f}, %D {tool['stoch_d']:.0f} (above 80 high, below 20 low)")
    if "adx" in tool:
        lines.append(f"- ADX 14: {tool['adx']:.0f} (above 25 = strong trend), +DI {tool['plus_di']:.0f}, -DI {tool['minus_di']:.0f}")
    lines.append(f"- Volume: {tool['obv']}")
    return "\n\nTool 6, chart reading (support, resistance, trend, candles, moving averages):\n" + "\n".join(lines)
