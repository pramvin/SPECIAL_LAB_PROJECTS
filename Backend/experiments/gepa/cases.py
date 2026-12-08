"""GEPA experiment, step 0: build the exam cases. No LLM, no network, no writes.

Plan: specs/gepa-experiment/PLAN.md. Run from Backend/:
    .venv/bin/python -m experiments.gepa.cases [--db planwise.db]
    .venv/bin/python -m unittest tests.test_gepa_cases -v

One case = one stock on one decision day (every 5 trading days):
  input  the last 61 daily bars, rebased so the last close is 100, with indicators from the app's own
         `agents.sources.compute_metrics`, plus three tools computed from data up to the decision day only:
         the big-move ML model (trained on 2017-2021, so every case here is out of sample), the stock
         compared with the median stock that day, and the market backdrop and volatility trend;
         no ticker, no company name, no date
  task D label 1 if the 5-day return (buy at the next open, sell at the close 5 days later) beats the
         median of every eligible stock that day
  task P label 1 if |return - median| is in that day's top 20% (the big-move signal the project already has)
  task T (`build_trade_cases`) one case = one buy signal on any day, with Tool 6 (chart reading). Buy at the next
         open, stop under the signal's level, target 2x the risk; label 1 if the target comes first within 10 days
Splits are by time, with one skipped decision day between sets. Nothing after the decision day reaches
the input text or the features.
"""
from __future__ import annotations

import argparse
import random
import re
import sqlite3
from bisect import bisect_right
from dataclasses import dataclass
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from agents import sources
from experiments.gepa.chart import SETUP_TEXT, find_setups, read_chart, render_chart
from pipeline import bigmove

BARS = 61            # bars in the input window (the decision day is the last one)
HORIZON = 5          # trading days from the next open to the exit close
STEP = 5             # decision days are 5 trading days apart, so labels never overlap
TRADE_DAYS = 10      # task T: the trade is closed after this many days if neither level was reached
REWARD = 2.0         # task T: the target is this many times the risk
TRADE_COST = 0.002   # task T: 0.2% for buying and selling
SEED = 20261205
TRAIN_WEEKS, VAL_WEEKS = 42, 20
PER_WEEK = {"train": 10, "val": 10, "test": 40}
P_TEST_PER_WEEK = 10  # task P is scored on this many of each test week's cases
GROUP_SIZE = 5        # cases of one week that form one GEPA "instance"
MIN_UNIVERSE = 100    # fewer eligible stocks than this on a day: the day is dropped
BIG_SHARE = 0.20
CLOSES_SHOWN = 30
SPLITS = ("train", "val", "test")
NY = ZoneInfo("America/New_York")
FILING_WINDOW_DAYS = 10   # Tool 5 lists filings from this many trading days back
EARNINGS_CYCLE_DAYS = 63  # about one quarter of trading days
ITEM_TEXT = {  # SEC Form 8-K item numbers, in plain words
    "1.01": "new material agreement", "1.02": "agreement ended", "1.03": "bankruptcy", "1.05": "cybersecurity incident",
    "2.01": "acquisition or sale completed", "2.02": "earnings release", "2.03": "new debt obligation",
    "2.04": "debt accelerated", "2.05": "restructuring costs", "2.06": "asset impairment", "3.01": "listing problem",
    "3.02": "unregistered share sale", "4.01": "auditor change", "4.02": "financial statements not reliable",
    "5.01": "change of control", "5.02": "officer or director change", "5.03": "charter or bylaw change",
    "5.07": "shareholder vote results", "7.01": "Regulation FD disclosure", "8.01": "other event",
}


@dataclass
class Prices:
    """Wide tables, one row per trading day, one column per ticker."""
    open: pd.DataFrame
    high: pd.DataFrame
    low: pd.DataFrame
    close: pd.DataFrame
    volume: pd.DataFrame


@dataclass
class Case:
    id: str
    split: str
    week: int                 # decision-day number inside its split
    group: str                # GEPA instance: 5 cases of the same week
    decision_date: str        # bookkeeping only, never shown to the model
    ticker: str               # bookkeeping only, never shown to the model
    text: str                 # exactly what the model reads
    features: dict            # numeric indicators for the logistic baseline (C2)
    excess_return: float      # 5-day return minus that day's median return
    label_beat: int           # task D
    label_big: int            # task P
    in_p_test: bool = True    # False for test cases outside the task-P subset
    tool_bigmove: float | None = None  # the big-move model's probability, for the "tool alone" control
    tool_filings: dict | None = None   # Tool 5 as data (what the text was made from)
    # task T only
    label_trade: int | None = None     # 1 = the target was reached before the stop
    trade_exit: str = ""               # "target", "stop" or "time"
    trade_return: float = 0.0          # what the trade made after cost
    setup: str = ""                    # which buy signal: bounce, breakout or pullback
    numbers: dict | None = None        # what the simple-formula control (C5) gets


def load_prices(db_path: str) -> Prices:
    """Read `prices` from a local SQLite file, read-only (never touches DATABASE_URL or Neon)."""
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        frame = pd.read_sql_query("SELECT ticker, date, open, high, low, close, volume FROM prices", conn)
    finally:
        conn.close()
    wide = {name: frame.pivot(index="date", columns="ticker", values=name).sort_index()
            for name in ("open", "high", "low", "close", "volume")}
    return Prices(**wide)


def load_filings(db_path: str) -> dict[str, pd.DataFrame] | None:
    """{ticker: filings sorted by time} from the local `sec_filings` table, or None when the table is missing."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'sec_filings'").fetchone():
            return None
        frame = pd.read_sql_query("SELECT ticker, accepted_at, items FROM sec_filings", conn)
    finally:
        conn.close()
    frame["at"] = pd.to_datetime(frame["accepted_at"], utc=True).dt.tz_convert(NY)
    return {k: g.sort_values("at") for k, g in frame.groupby("ticker")}


# ---------------------------------------------------------------------------
# Decision days and splits
# ---------------------------------------------------------------------------

def decision_positions(n_days: int) -> list[int]:
    """Row numbers of the decision days: enough history before, a full exit window after."""
    return list(range(BARS - 1, n_days - HORIZON, STEP))


def split_positions(positions: list[int]) -> dict[str, list[int]]:
    """train | skip one | validation | skip one | test (the rest)."""
    a = TRAIN_WEEKS
    b = a + 1
    c = b + VAL_WEEKS
    d = c + 1
    return {"train": positions[:a], "val": positions[b:c], "test": positions[d:]}


# ---------------------------------------------------------------------------
# One decision day
# ---------------------------------------------------------------------------

def _bar_ok(prices: Prices) -> pd.DataFrame:
    ok = pd.DataFrame(True, index=prices.close.index, columns=prices.close.columns)
    for frame in (prices.open, prices.high, prices.low, prices.close, prices.volume):
        ok &= frame.notna()
    ok &= (prices.close > 0) & (prices.open > 0) & (prices.high >= prices.low)
    return ok


def eligible(prices: Prices, ok: pd.DataFrame, i: int) -> list[str]:
    """Tickers with a clean window, a clean entry open and exit close, and some recent volume."""
    window = ok.iloc[i - BARS + 1:i + 1].all()
    exit_ok = ok.iloc[i + 1] & ok.iloc[i + HORIZON]
    traded = prices.volume.iloc[i - 19:i + 1].sum() > 0
    mask = window & exit_ok & traded
    return sorted(mask.index[mask.to_numpy()])


def forward_returns(prices: Prices, i: int, tickers: list[str]) -> pd.Series:
    entry = prices.open.iloc[i + 1][tickers]
    exit_ = prices.close.iloc[i + HORIZON][tickers]
    return exit_ / entry - 1.0


def make_features(prices: Prices, i: int, ticker: str, tools: dict | None = None) -> dict:
    """Indicators of the rebased window, using only bars up to and including row i."""
    sl = slice(i - BARS + 1, i + 1)
    scale = 100.0 / float(prices.close.iloc[i][ticker])
    rows = [{"close": c * scale, "high": h * scale, "low": lo * scale, "volume": v}
            for c, h, lo, v in zip(prices.close.iloc[sl][ticker], prices.high.iloc[sl][ticker],
                                   prices.low.iloc[sl][ticker], prices.volume.iloc[sl][ticker])]
    metrics = sources.compute_metrics(rows)
    out = {}
    for name, value in metrics.items():
        if name.startswith("_") or name == "close":
            continue
        # the app's compute_metrics calls this "52-week"; with 61 bars it is the 61-day high
        out["high_61d_gap" if name == "high_52w_gap" else name] = value
    out["_closes"] = [round(r["close"], 2) for r in rows[-CLOSES_SHOWN:]]
    if tools:
        out["_tools"] = tools
    return out


def chart_tool(prices: Prices, i: int, ticker: str) -> dict:
    """Tool 6 data, from the same rebased window as the indicators (bars up to and including row i)."""
    sl = slice(i - BARS + 1, i + 1)
    scale = 100.0 / float(prices.close.iloc[i][ticker])
    frames = {k: getattr(prices, k).iloc[sl][ticker] for k in ("open", "high", "low", "close", "volume")}
    bars = [{k: float(v) * (1.0 if k == "volume" else scale) for k, v in zip(frames, row)}
            for row in zip(*frames.values())]
    history = (prices.close.iloc[max(0, i - 259):i + 1][ticker].dropna() * scale).tolist()  # for SMA 100/200
    return read_chart(bars, sources.compute_metrics(bars), history)


def trade_outcome(o, h, lo, c, i: int, stop: float) -> dict:
    """Buy at the open of day i+1, sell at the stop or at REWARD times the risk above the buy price, else at the close
    of day i+TRADE_DAYS. A day that touches both counts as the stop. {} when there is no trade to judge."""
    sl = slice(i + 1, i + TRADE_DAYS + 1)
    if i + TRADE_DAYS >= len(c) or np.isnan(np.r_[o[sl], h[sl], lo[sl], c[sl]]).any() or not o[i + 1] > stop:
        return {}  # not enough days, a hole in the prices, or it opened below the stop (no order)
    entry = o[i + 1]
    target = entry + REWARD * (entry - stop)
    exit_, price = "time", c[i + TRADE_DAYS]
    for day in range(i + 1, i + TRADE_DAYS + 1):
        if lo[day] <= stop:
            exit_, price = "stop", min(o[day], stop)
            break
        if h[day] >= target:
            exit_, price = "target", max(o[day], target)
            break
    return {"label_trade": int(exit_ == "target"), "trade_exit": exit_, "trade_return": float(price / entry - 1 - TRADE_COST)}


def day_tools(prices: Prices, i: int, names: list[str], bigmove_scores=None) -> dict[str, dict]:
    """Per ticker: the stock compared with the median stock, the market backdrop, the volatility trend and
    (when the model file exists) the big-move probability. Only rows up to and including row i are read."""
    close = prices.close
    now = close.iloc[i][names]
    tools: dict[str, dict] = {t: {"market": {}} for t in names}
    for days in (5, 20, 60):
        ret = now / close.iloc[i - days][names] - 1.0
        median, pct = float(ret.median()), ret.rank(pct=True)
        for t in names:
            tools[t][f"rel{days}"], tools[t][f"pct{days}"] = float(ret[t] - median), float(pct[t])
            tools[t]["market"][f"r{days}"] = median
            if days == 5:
                tools[t]["market"]["breadth5"] = float((ret > 0).mean())
    rets = close.iloc[i - BARS + 1:i + 1][names].pct_change(fill_method=None).iloc[1:]
    ratio = rets.iloc[-20:].std() / rets.iloc[:-20].std()
    scores = None
    if bigmove_scores is not None and len(bigmove_scores):
        try:
            scores = bigmove_scores.xs(close.index[i], level=0).reindex(names)
        except KeyError:
            scores = None
    pct_big = scores.rank(pct=True) if scores is not None else None
    for t in names:
        if np.isfinite(ratio[t]):
            tools[t]["vol_ratio"] = float(ratio[t])
        if scores is not None and np.isfinite(scores[t]):
            tools[t]["bigmove_p"], tools[t]["bigmove_pct"] = float(scores[t]), float(pct_big[t])
    return tools


LABELS = {k: v for k, v in sources.METRIC_LABELS.items() if k not in ("close", "high_52w_gap", "ma200_gap", "sma200")}
LABELS["high_61d_gap"] = "Price vs 61-day high"
PERCENT = set(sources.PERCENT_METRICS) | {"high_61d_gap"}


def render(features: dict) -> str:
    """The text the model reads: metrics and recent closes on a 100-based scale, no names, no dates."""
    lines = []
    for name, value in features.items():
        if name.startswith("_"):
            continue
        shown = f"{value * 100:.2f}%" if name in PERCENT else f"{value:.2f}"
        lines.append(f"- {LABELS.get(name, name)}: {shown}")
    closes = features["_closes"]
    recent = [f"day {k - len(closes) + 1}: {c:.2f}" for k, c in enumerate(closes)]
    text = ("Prices are rebased so that the last close is 100. The stock and the dates are hidden.\n\n"
            "Tool 1, chart and indicators:\n" + "\n".join(lines) + "\n\nRecent closes (day 0 is the last day):\n"
            + "\n".join(recent))
    return text + render_tools(features.get("_tools") or {})


def filings_tool(filings: dict[str, pd.DataFrame], dates: list[str], i: int, ticker: str) -> dict:
    """Tool 5 data for one case: SEC 8-K filings known before the entry open (09:30 New York time on day i+1).

    `recent`: [(when, count, items)] for the last FILING_WINDOW_DAYS trading days, one entry per set of item codes.
    `last_earnings_days`: trading days since the last earnings release (item 2.02), None when none is on record.
    """
    frame = filings.get(ticker)
    out = {"recent": [], "last_earnings_days": None}
    if frame is None:
        return out
    cutoff = pd.Timestamp(f"{dates[i + 1]} 09:30", tz=NY)
    known = frame[frame["at"] < cutoff]
    groups: dict[str, list] = {}
    for at, items in zip(known["at"], known["items"]):
        day = at.strftime("%Y-%m-%d")
        after_close = day > dates[i] or (day == dates[i] and at.hour >= 16)
        ago = 0 if day >= dates[i] else i - (bisect_right(dates, day) - 1)
        if "2.02" in items.split(","):
            out["last_earnings_days"] = ago
        if ago <= FILING_WINDOW_DAYS:
            when = ("after the close of the decision day, before the entry open" if after_close else
                    "during the decision day" if ago == 0 else f"{ago} trading day{'s' if ago > 1 else ''} before the decision day")
            groups.setdefault(items, []).append((at, when))
    for items, hits in groups.items():
        out["recent"].append((max(hits)[1], len(hits), items, max(hits)[0]))
    out["recent"] = [(w, n, it) for w, n, it, _ in sorted(out["recent"], key=lambda r: r[3], reverse=True)]
    return out


def render_filings(tool: dict) -> str:
    lines = []
    for when, count, items in tool["recent"][:5]:
        codes = [c for c in items.split(",") if c and c != "9.01"]
        words = ", ".join(f"{ITEM_TEXT.get(c, 'item ' + c)} ({c})" for c in codes) or "exhibits only (9.01)"
        lines.append(f"- {when}: {words}" + (f" [{count} filings of this type]" if count > 1 else ""))
    if not lines:
        lines.append(f"- No 8-K filings in the last {FILING_WINDOW_DAYS} trading days.")
    days = tool["last_earnings_days"]
    lines.append("- Last earnings release: " + (f"{days} trading days before the decision day (companies report about every "
                 f"{EARNINGS_CYCLE_DAYS} trading days)" if days is not None else "none on record in the data we have"))
    return ("\n\nTool 5, SEC 8-K filings known before the entry open (company event notices; you see the type and "
            "timing, not the text):\n" + "\n".join(lines))


def render_tools(tools: dict) -> str:
    """Tools 2 to 4 as plain sentences. A tool with no data is left out."""
    out = []
    if "bigmove_p" in tools:
        out.append("\n\nTool 2, ML big-move model (a trained model; it says how far the stock could move, not which way):\n"
                   f"- Chance that this stock's next 5-day move is among the 20% largest, up or down, compared with the "
                   f"median stock: {tools['bigmove_p'] * 100:.0f}% (an average stock: 20%, the top tenth of stocks: about 45%)\n"
                   f"- Higher than {tools['bigmove_pct'] * 100:.0f}% of the large US stocks today")
    if "rel5" in tools:
        rows = [f"- {d}-day return vs the median stock: {tools[f'rel{d}'] * 100:+.1f}% "
                f"(ahead of {tools[f'pct{d}'] * 100:.0f}% of stocks)" for d in (5, 20, 60)]
        out.append("\n\nTool 3, compared with the median large US stock today:\n" + "\n".join(rows))
        market = tools["market"]
        lines = [f"- The median stock: 5-day {market['r5'] * 100:+.1f}%, 20-day {market['r20'] * 100:+.1f}%, "
                 f"60-day {market['r60'] * 100:+.1f}%; {market['breadth5'] * 100:.0f}% of stocks rose over the last 5 days"]
        if "vol_ratio" in tools:
            ratio = tools["vol_ratio"]
            word = "rising" if ratio > 1.15 else "falling" if ratio < 0.87 else "steady"
            lines.append(f"- This stock's daily volatility over the last 20 days vs the 40 days before: {ratio:.2f}x ({word})")
        out.append("\n\nTool 4, market backdrop and volatility trend:\n" + "\n".join(lines))
    if "filings" in tools:
        out.append(render_filings(tools["filings"]))
    return "".join(out)


# ---------------------------------------------------------------------------
# All cases
# ---------------------------------------------------------------------------

def build_cases(prices: Prices, seed: int = SEED, per_week: dict | None = None,
                filings: dict[str, pd.DataFrame] | None = None) -> list[Case]:
    per_week = per_week or PER_WEEK
    ok = _bar_ok(prices)
    dates = list(prices.close.index)
    bm_scores = bigmove.score_all(bigmove.load_bundle(), prices.close, prices.volume)
    plan = split_positions(decision_positions(len(dates)))
    cases: list[Case] = []
    for split in SPLITS:
        for week, i in enumerate(plan[split]):
            names = eligible(prices, ok, i)
            if len(names) < MIN_UNIVERSE:
                continue
            ret = forward_returns(prices, i, names)
            excess = ret - ret.median()
            big_cut = excess.abs().quantile(1.0 - BIG_SHARE)
            rng = random.Random(f"{seed}-{i}")
            picked = rng.sample(names, min(per_week[split], len(names)))
            tools = day_tools(prices, i, names, bm_scores)
            for pos, ticker in enumerate(picked):
                tool5 = filings_tool(filings, dates, i, ticker) if filings is not None else None
                feats = make_features(prices, i, ticker, dict(tools[ticker], **({"filings": tool5} if tool5 else {})))
                cases.append(Case(
                    id=f"{split}-{week:02d}-{pos:02d}", split=split, week=week,
                    group=f"{split}-{week:02d}-{pos // GROUP_SIZE}", decision_date=str(dates[i]),
                    ticker=ticker, text=render(feats), features={k: v for k, v in feats.items() if not k.startswith("_")},
                    excess_return=float(excess[ticker]),
                    label_beat=int(excess[ticker] > 0), label_big=int(abs(excess[ticker]) > big_cut),
                    in_p_test=split != "test" or pos < P_TEST_PER_WEEK, tool_bigmove=tools[ticker].get("bigmove_p"), tool_filings=tool5))
    return cases


def build_trade_cases(prices: Prices, filings: dict[str, pd.DataFrame] | None = None) -> list[Case]:
    """Task T: every buy signal in the same three time ranges as the other tasks (any day, not every 5th).
    A stock gives no second signal while its last trade could still be open."""
    ok = _bar_ok(prices)
    dates = list(prices.close.index)
    bm_scores = bigmove.score_all(bigmove.load_bundle(), prices.close, prices.volume)
    plan = split_positions(decision_positions(len(dates)))
    spans = {split: (plan[split][0], plan[split][-1]) for split in ("train", "val")}
    spans["test"] = (plan["test"][0], len(dates) - TRADE_DAYS - 1)

    by_day: dict[int, list] = {}
    for ticker in prices.close.columns:
        o, h, lo, c, v = (getattr(prices, k)[ticker].to_numpy(dtype=float) for k in ("open", "high", "low", "close", "volume"))
        last = -TRADE_DAYS
        for i, setup, stop in find_setups(o, h, lo, c, v):
            result = trade_outcome(o, h, lo, c, i, stop) if i - last >= TRADE_DAYS else {}
            if result:
                last = i
                by_day.setdefault(i, []).append((ticker, setup, stop * 100.0 / c[i], result))

    cases: list[Case] = []
    for split in SPLITS:
        first, final = spans[split]
        count: dict[int, int] = {}
        for i in range(first, final + 1):
            if i not in by_day:
                continue
            names = eligible(prices, ok, i)
            if len(names) < MIN_UNIVERSE:
                continue
            ret = forward_returns(prices, i, names)
            excess = ret - ret.median()
            big_cut = excess.abs().quantile(1.0 - BIG_SHARE)
            tools = day_tools(prices, i, names, bm_scores)
            week = (i - first) // STEP
            for ticker, setup, stop, result in by_day[i]:
                if ticker not in names:
                    continue
                pos = count[week] = count.get(week, -1) + 1
                tool5 = filings_tool(filings, dates, i, ticker) if filings is not None else None
                feats = make_features(prices, i, ticker, dict(tools[ticker], **({"filings": tool5} if tool5 else {})))
                shown = {k: v for k, v in feats.items() if not k.startswith("_")}
                tool6 = chart_tool(prices, i, ticker)
                risk = 100.0 - stop
                ask = (f"\n\nThe trade to judge: {SETUP_TEXT[setup]}. Buy at the next open (the last close is 100). "
                       f"STOP {stop:.2f} (-{risk:.1f}%). TARGET: your buy price plus {REWARD:.0f} times the distance down "
                       f"to the stop (about {100 + REWARD * risk:.2f} if you buy at 100). At most {TRADE_DAYS} trading days.")
                numbers = {**shown, **{k: tools[ticker].get(k) for k in ("rel5", "rel20", "rel60", "vol_ratio", "bigmove_p")},
                           **{k: tool6.get(k) for k in ("adx", "plus_di", "minus_di", "stoch_k")},
                           "risk_atr": risk / tool6["atr"], **{name: int(name == setup) for name in SETUP_TEXT}}
                cases.append(Case(
                    id=f"{split}-{week:02d}-{pos:03d}", split=split, week=week, group=f"{split}-{week:02d}-{pos // GROUP_SIZE}",
                    decision_date=str(dates[i]), ticker=ticker, text=render(feats) + render_chart(tool6) + ask,
                    features=shown, excess_return=float(excess[ticker]), label_beat=int(excess[ticker] > 0),
                    label_big=int(abs(excess[ticker]) > big_cut), tool_bigmove=tools[ticker].get("bigmove_p"),
                    tool_filings=tool5, setup=setup, numbers=numbers, **result))
    return cases


def shuffled_labels(cases: list[Case], field_name: str, seed: int = SEED) -> dict[str, int]:
    """Control C1: permute the labels among the cases of the same week, so each week keeps its base rate."""
    by_week: dict[tuple, list[Case]] = {}
    for case in cases:
        by_week.setdefault((case.split, case.week), []).append(case)
    out: dict[str, int] = {}
    for key, members in sorted(by_week.items()):
        labels = [getattr(c, field_name) for c in members]
        random.Random(f"{seed}-shuffle-{field_name}-{key}").shuffle(labels)
        out.update({c.id: lab for c, lab in zip(members, labels)})
    return out


_DATE_LIKE = re.compile(r"\b(19|20)\d\d\b|\d{4}-\d{2}-\d{2}")


def leaks(cases: list[Case]) -> list[str]:
    """Ids whose text shows its ticker as a whole word or anything shaped like a year or a date."""
    bad = []
    for case in cases:
        if re.search(r"\b" + re.escape(case.ticker) + r"\b", case.text) or _DATE_LIKE.search(case.text):
            bad.append(case.id)
    return bad


def summary(cases: list[Case]) -> str:
    lines = ["split  weeks  cases  beat%  big%  first date   last date"]
    for split in SPLITS:
        rows = [c for c in cases if c.split == split]
        if not rows:
            lines.append(f"{split:<6} 0")
            continue
        lines.append(f"{split:<6} {len({c.week for c in rows}):>5} {len(rows):>6} "
                     f"{100 * np.mean([c.label_beat for c in rows]):>6.1f} "
                     f"{100 * np.mean([c.label_big for c in rows]):>5.1f}  "
                     f"{min(c.decision_date for c in rows)}  {max(c.decision_date for c in rows)}")
    p_rows = [c for c in cases if c.split == "test" and c.in_p_test]
    lines.append(f"test cases scored for task P: {len(p_rows)}")
    lines.append(f"cases whose text shows its ticker or a date: {len(leaks(cases))}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default="planwise.db")
    args = parser.parse_args()
    cases = build_cases(load_prices(args.db), filings=load_filings(args.db))
    print(summary(cases))
    sample = next((c for c in cases if c.split == "train"), None)
    if sample:
        print("\n--- example input (what the model would read) ---\n" + sample.text[:700] + "\n...")


if __name__ == "__main__":
    main()
