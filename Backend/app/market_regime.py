"""Market mood: is the S&P 500 calm or volatile right now? (not a direction)

Label = how hard SPY swung over the last 20 trading days, with two thresholds so the label does not
flicker: it turns "volatile" above ENTER and goes back to "calm" only below EXIT.
Thresholds are the 75th / 60th percentile of SPY's 20-day volatility over 1999-2014 (offline test,
`.okf/experiments/market-regime.md`). Over 2020-2026 the next 20 days swung about 1.7x harder after a
"volatile" label than after a "calm" one, but the gap is smaller inside single years, so the UI
shows it as a rough guide and says so.
"""
import math
import statistics
import threading
import time

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api")

ENTER = 0.209    # annualised 20-day volatility that switches the label to "volatile"
EXIT = 0.168     # ... and the level it must fall below to switch back to "calm"
TYPICAL = 0.151  # median 20-day volatility 1999-2014, shown as "usual"
WINDOW = 20
CACHE_S = 6 * 3600

FETCH = None  # tests inject a function returning (dates, closes); None means Yahoo Finance
_cache: dict = {}
_lock = threading.Lock()


def classify(closes: list[float]) -> dict | None:
    """Label from daily closes (oldest first). Needs WINDOW + 1 closes; the state is replayed from the start."""
    if len(closes) < WINDOW + 1:
        return None
    rets = [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]
    volatile = False
    vol = 0.0
    for i in range(WINDOW, len(rets) + 1):
        vol = statistics.stdev(rets[i - WINDOW:i]) * math.sqrt(252)
        if not volatile and vol > ENTER:
            volatile = True
        elif volatile and vol < EXIT:
            volatile = False
    return {
        "label": "volatile" if volatile else "calm",
        "vol20": round(vol, 4),
        "enter": ENTER,
        "exit": EXIT,
        "typical": TYPICAL,
    }


def fetch_spy() -> tuple[list[str], list[float]]:
    import yfinance as yf
    df = yf.Ticker("SPY").history(period="2y", auto_adjust=True)["Close"].dropna()
    return [d.strftime("%Y-%m-%d") for d in df.index], [float(x) for x in df.values]


@router.get("/market-regime")
def market_regime():
    """Calm or volatile, from SPY daily closes (Yahoo Finance, unofficial). Cached 6 hours."""
    with _lock:
        hit = _cache.get("v")
        if hit and time.time() - hit[0] < CACHE_S:
            return hit[1]
    try:
        dates, closes = (FETCH or fetch_spy)()
    except Exception:
        raise HTTPException(502, "Market data unavailable")
    result = classify(closes)
    if result is None:
        raise HTTPException(502, "Not enough market data")
    result.update(as_of=dates[-1], source="Yahoo Finance, SPY")
    with _lock:
        _cache["v"] = (time.time(), result)
    return result
