"""GEPA experiment, step 1: ask the model, parse the answer, cache every call, and run the smoke test.

Plan: specs/gepa-experiment/PLAN.md. Run from Backend/:
    .venv/bin/python -m experiments.gepa.run --task D --n 10 --fake      # no network, checks the plumbing
    .venv/bin/python -m experiments.gepa.run --task D --n 10             # needs local Ollama with qwen3:8b

The smoke test only measures: how many answers parse, whether the probabilities vary, how long a call takes,
and whether the same input gives the same answer. It does not measure skill (10 cases cannot).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests

from experiments.gepa import cases as gc
from experiments.gepa import scoring as sc

HERE = os.path.dirname(__file__)
CACHE_DIR = os.path.join(HERE, "cache")
CALL_TIMEOUT = 300  # the first call also loads the model into memory
DEFAULT_MODEL = os.environ.get("GEPA_MODEL", "qwen3:8b")
DEFAULT_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
PLANNED_CALLS = 8900  # PLAN.md section 9, steps 1 to 4

# The model fills the fields in this order, so it writes its analysis before it commits to a number.
SCHEMA = {"type": "object",
          "properties": {"chart": {"type": "string"}, "indicators": {"type": "string"}, "big_move_tool": {"type": "string"},
                         "compare": {"type": "string"}, "filings": {"type": "string"}, "reason": {"type": "string"}, "p": {"type": "number"}},
          "required": ["chart", "indicators", "big_move_tool", "compare", "filings", "reason", "p"]}

COMMON = (
    "You are a careful stock analyst. You get one large US stock described only by numbers: a 61-day price chart "
    "(rebased so the last close is 100), indicators, and four more tools: an ML big-move model, a comparison with "
    "the median stock, the market backdrop with a volatility trend, and the company's recent SEC 8-K filings (you see their type and timing, not their text). The stock and the dates are hidden. You have "
    "no other information. Everything you are shown is the PAST; you estimate the NEXT 5 trading days, and a past "
    "5-day move says little about the next one.\n"
    "Reply with one JSON object, filling the fields in this order, each in one or two short sentences:\n"
    "- chart: what the shape of the 61 days and the last 30 closes show\n"
    "- indicators: what RSI, MACD, the moving averages, the Bollinger bands and volume show\n"
    "- big_move_tool: what the big-move model says, and whether the chart and volatility agree with it\n"
    "- compare: what the comparison with the median stock and the market backdrop say\n"
    "- filings: what the recent SEC filings and the time since the last earnings release say\n"
    "- reason: how you weigh the evidence\n"
    "- p: your probability as a number from 0 to 1 with two decimals (for example 0.37)\n"
    "Use the range. Weak or mixed evidence: stay near the average. Several signals pointing the same way: move clearly "
    "away from it. Different stocks should usually get different numbers; do not give every stock the same answer.")

# Task T (a short-term trade) has 10 days and Tool 6, so those parts of the common text are swapped.
TRADE_COMMON = COMMON
for _old, _new in (
        ("four more tools: an ML big-move model", "five more tools: chart reading (support, resistance, trend, candles, "
         "moving averages), an ML big-move model"),
        ("NEXT 5 trading days, and a past 5-day move says little about the next one", "NEXT 10 trading days"),
        ("what the shape of the 61 days and the last 30 closes show", "what the shape of the price, the support and "
         "resistance levels, the trend structure, the candles and the moving averages show")):
    assert _old in TRADE_COMMON
    TRADE_COMMON = TRADE_COMMON.replace(_old, _new)

TASKS = {
    "T": {
        "base_rate": 0.24, "label": "label_trade",  # share of target-first among the training signals
        "system": ("Question: a buy signal fired on this stock; it is described under 'The trade to judge'. You buy at the "
                   "next day's open with a STOP below and a TARGET 2 times as far above. What is the probability that the "
                   "price reaches TARGET before it falls to STOP within 10 trading days? If the stop comes first, or neither "
                   "is reached, the answer is no. Across many signals the average is 0.24. Only the third of the signals "
                   "with the highest probability will be bought, so what counts most is giving better signals higher numbers "
                   "than worse ones.\n\n" + TRADE_COMMON),
    },
    "D": {
        "base_rate": 0.5, "label": "label_beat",
        "system": ("Question: what is the probability that this stock's return over the next 5 trading days (bought at the "
                   "next day's open, sold at the close of the 5th day) is HIGHER than the median return of all large US "
                   "stocks over the same days? Across many stocks the average answer is 0.50; clear evidence can justify "
                   "answers between 0.30 and 0.70. The big-move model does not tell you the direction, so do not use it "
                   "to say up or down.\n\n" + COMMON),
    },
    "P": {
        "base_rate": 0.2, "label": "label_big",
        "system": ("Question: what is the probability that this stock's return over the next 5 trading days (bought at the "
                   "next day's open, sold at the close of the 5th day) will be far from the median return of all large US "
                   "stocks over the same days, up or down: among the 20% largest gaps that week? Across many stocks the "
                   "average answer is 0.20; clear evidence can justify answers between 0.05 and 0.60.\n\n" + COMMON),
    },
}


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def parse_reply(content: str) -> tuple[float, str]:
    """Return (p, reason) or raise ValueError. p must be a real number in [0, 1] (booleans do not count)."""
    try:
        data = json.loads(content)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"not JSON: {str(content)[:60]!r}") from exc
    if not isinstance(data, dict):
        raise ValueError("JSON is not an object")
    p = data.get("p")
    if isinstance(p, bool) or not isinstance(p, (int, float)) or p != p:
        raise ValueError("p is missing or not a number")
    if not 0.0 <= float(p) <= 1.0:
        raise ValueError(f"p outside 0..1: {p}")
    reason = data.get("reason")
    return float(p), reason if isinstance(reason, str) else ""


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class OllamaLLM:
    """Local Ollama (`ollama serve`): temperature 0, thinking off, JSON schema. No token, nothing leaves the machine."""

    def __init__(self, model: str = DEFAULT_MODEL, url: str = DEFAULT_URL, num_ctx: int = 4096):
        self.model, self.url, self.num_ctx = model, url.rstrip("/"), num_ctx

    def check(self) -> None:
        """Raise RuntimeError with a plain message if Ollama is not running or the model is not pulled."""
        try:
            tags = requests.get(f"{self.url}/api/tags", timeout=10)
            tags.raise_for_status()
        except (requests.RequestException, ValueError) as exc:
            raise RuntimeError(f"Ollama is not answering at {self.url} ({type(exc).__name__}). Start it with `ollama serve`.") from None
        names = {m.get("name", "") for m in tags.json().get("models", [])}
        if self.model not in names and f"{self.model}:latest" not in names:
            raise RuntimeError(f"Model {self.model} is not pulled yet. Run `ollama pull {self.model}`.")

    def ask(self, system: str, user: str) -> dict:
        t0 = time.time()
        try:
            reply = requests.post(
                f"{self.url}/api/chat",
                json={"model": self.model, "stream": False, "think": False, "format": SCHEMA,
                      "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                      "options": {"temperature": 0, "num_ctx": self.num_ctx}},
                timeout=CALL_TIMEOUT)
            reply.raise_for_status()
            body = reply.json()
        except (requests.RequestException, ValueError) as exc:
            raise requests.RequestException(f"{type(exc).__name__}: {exc}"[:300]) from None
        return {"content": (body.get("message") or {}).get("content", ""), "model": self.model,
                "tokens_in": int(body.get("prompt_eval_count") or 0), "tokens_out": int(body.get("eval_count") or 0),
                "ms": int((time.time() - t0) * 1000)}


class FakeLLM:
    """Deterministic stand-in for tests and `--fake`: p comes from a hash of the prompt, never from the label."""

    model = "fake"

    def __init__(self, content: str | None = None):
        self.content, self.calls = content, 0

    def ask(self, system: str, user: str) -> dict:
        self.calls += 1
        if self.content is not None:
            text = self.content
        else:
            p = 0.5 + 0.3 * (hashlib.sha1(user.encode()).digest()[0] / 255 - 0.5)
            text = json.dumps({"p": round(p, 3), "reason": "fake"})
        return {"content": text, "model": self.model, "tokens_in": 1000, "tokens_out": 30, "ms": 5}


class CachedLLM:
    """Remembers every answer on disk (JSON lines) so a run can stop and continue without paying twice."""

    def __init__(self, inner, path: str):
        self.inner, self.path = inner, path
        self.hits = self.misses = 0
        self._lock = threading.Lock()
        self._store: dict[str, dict] = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        row = json.loads(line)
                        self._store[row["key"]] = row["reply"]
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
        guard = os.path.join(os.path.dirname(path), ".gitignore")
        if not os.path.exists(guard):
            with open(guard, "w", encoding="utf-8") as fh:
                fh.write("*\n")

    @property
    def model(self) -> str:
        return self.inner.model

    def key(self, system: str, user: str) -> str:
        return hashlib.sha256(json.dumps([self.model, system, user], ensure_ascii=False).encode()).hexdigest()

    def ask(self, system: str, user: str) -> dict:
        key = self.key(system, user)
        with self._lock:
            if key in self._store:
                self.hits += 1
                return dict(self._store[key], cached=True)
        reply = self.inner.ask(system, user)  # outside the lock: calls run in parallel
        with self._lock:
            self.misses += 1
            self._store[key] = reply
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"key": key, "reply": reply}, ensure_ascii=False) + "\n")
        return dict(reply, cached=False)


# ---------------------------------------------------------------------------
# One case, many cases
# ---------------------------------------------------------------------------

def answer_case(llm, system: str, case: gc.Case) -> dict:
    """Ask once; on an unreadable answer ask once more, telling the model what was wrong."""
    user = case.text
    result = {"id": case.id, "p": None, "reason": "", "valid": False, "error": None, "ms": 0,
              "tokens_in": 0, "tokens_out": 0, "attempts": 0}
    for attempt in range(2):
        result["attempts"] += 1
        try:
            reply = llm.ask(system, user)
        except requests.RequestException as exc:
            result["error"] = str(exc)[:300]
            continue  # a network failure is retried with the same prompt
        result["ms"] += int(reply.get("ms") or 0)
        result["tokens_in"] += int(reply.get("tokens_in") or 0)
        result["tokens_out"] += int(reply.get("tokens_out") or 0)
        try:
            result["p"], result["reason"] = parse_reply(reply["content"])
            result["valid"], result["error"] = True, None
            return result
        except ValueError as exc:
            result["error"] = str(exc)[:300]
            user = f"{case.text}\n\nYour previous reply was invalid ({exc}). Reply with one valid JSON object."
    return result


def run_cases(llm, system: str, cases: list[gc.Case], workers: int = 3) -> list[dict]:
    """Answers in the same order as `cases`. The gateway allows about 3 requests at a time."""
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return list(pool.map(lambda c: answer_case(llm, system, c), cases))


def used_p(result: dict, base_rate: float) -> float:
    """An unreadable answer is scored as the neutral answer, and counted in the invalid rate."""
    return result["p"] if result["valid"] else base_rate


# ---------------------------------------------------------------------------
# Smoke test (PLAN.md step 1)
# ---------------------------------------------------------------------------

def spread(cases: list[gc.Case], n: int) -> list[gc.Case]:
    """n cases spread evenly through the list, so every week of the split is represented."""
    if n >= len(cases):
        return list(cases)
    return [cases[int(k * len(cases) / n)] for k in range(n)]


def smoke(cached: CachedLLM, inner, task: str, cases: list[gc.Case], n: int = 50, repeat: int = 10,
          workers: int = 3) -> dict:
    spec = TASKS[task]
    picked = spread([c for c in cases if c.split == "train"], n)
    results = run_cases(cached, spec["system"], picked, workers)
    valid = [r for r in results if r["valid"]]
    ps = np.array([r["p"] for r in valid]) if valid else np.array([])
    again = [answer_case(inner, spec["system"], c) for c in picked[:repeat]]  # straight to the model, no cache
    same = [a["valid"] and b["valid"] and abs(a["p"] - b["p"]) < 1e-6 for a, b in zip(results, again)]
    ms = float(np.mean([r["ms"] for r in results])) if results else 0.0
    report = {
        "task": task, "model": cached.model, "cases": len(picked),
        "valid_rate": len(valid) / len(picked) if picked else 0.0,
        "p_mean": float(ps.mean()) if ps.size else None, "p_std": float(ps.std()) if ps.size else None,
        "p_min": float(ps.min()) if ps.size else None, "p_max": float(ps.max()) if ps.size else None,
        "p_distinct_2dp": int(len(set(np.round(ps, 2)))) if ps.size else 0,
        "ms_per_call": ms, "tokens_per_call": float(np.mean([r["tokens_in"] + r["tokens_out"] for r in results])) if results else 0.0,
        "same_answer_rate": float(np.mean(same)) if same else None,
        "hours_for_plan": ms / 1000 * PLANNED_CALLS / max(1, workers) / 3600,
        "errors": sorted({r["error"] for r in results if r["error"]})[:3],
        "neutral": spec["base_rate"],
    }
    ys = [getattr(c, spec["label"]) for c, r in zip(picked, results) if r["valid"]]
    tool = [(c.tool_bigmove, getattr(c, spec["label"])) for c in picked if c.tool_bigmove is not None]
    report["positives"] = int(sum(ys))
    report["model_auc"] = sc.auc(list(ps), ys) if ps.size else None
    report["tool_auc"] = sc.auc([a for a, _ in tool], [b for _, b in tool]) if tool else None
    report["gates"] = {  # thresholds are guesses written before the run (PLAN.md step 1)
        "valid_rate >= 0.95": report["valid_rate"] >= 0.95,
        "p_distinct_2dp >= 5 and p_std >= 0.02": report["p_distinct_2dp"] >= 5 and (report["p_std"] or 0) >= 0.02,
    }
    return report


def format_report(report: dict) -> str:
    f = lambda v, nd=3: "n/a" if v is None else f"{v:.{nd}f}"  # noqa: E731
    lines = [f"model {report['model']} | task {report['task']} | {report['cases']} cases",
             f"valid answers      {100 * report['valid_rate']:.0f}%",
             f"p mean/std         {f(report['p_mean'])} / {f(report['p_std'])}   (neutral answer {report['neutral']})",
             f"p min..max         {f(report['p_min'])} .. {f(report['p_max'])}   distinct values (2 dp): {report['p_distinct_2dp']}",
             f"time per call      {report['ms_per_call'] / 1000:.1f} s   tokens per call {report['tokens_per_call']:.0f}",
             f"same input, same answer  {f(report['same_answer_rate'], 2)}",
             f"AUC of the model's p {f(report['model_auc'], 2)} | AUC of the big-move tool alone {f(report['tool_auc'], 2)} "
             f"({report['positives']} yes of {report['cases']}; with so few cases this is a sanity check, not skill)",
             f"time for the planned {PLANNED_CALLS} calls at this speed: {report['hours_for_plan']:.1f} h (estimate)"]
    if report["errors"]:
        lines.append("errors: " + " | ".join(report["errors"]))
    lines += [f"gate {'PASS' if ok else 'FAIL'}: {name}" for name, ok in report["gates"].items()]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--task", choices=["D", "P"], default="D")  # T needs Tool 6: use learn.py
    parser.add_argument("--n", type=int, default=10)
    parser.add_argument("--repeat", type=int, default=3, help="cases asked twice to check the answer is stable")
    parser.add_argument("--workers", type=int, default=1, help="one local model: more workers only queue up")
    parser.add_argument("--db", default="planwise.db")
    parser.add_argument("--fake", action="store_true", help="no network: use a hash-based stand-in model")
    args = parser.parse_args()

    if args.fake:
        inner = FakeLLM()
    else:
        inner = OllamaLLM()
        try:
            inner.check()
        except RuntimeError as exc:
            raise SystemExit(str(exc))
    cached = CachedLLM(inner, os.path.join(CACHE_DIR, f"smoke-{args.task}-{inner.model.replace(':', '_')}.jsonl"))
    cases = gc.build_cases(gc.load_prices(args.db), filings=gc.load_filings(args.db))
    print(format_report(smoke(cached, inner, args.task, cases, n=args.n, repeat=args.repeat, workers=args.workers)))
    print(f"(cache: {cached.hits} hits, {cached.misses} new calls)")


if __name__ == "__main__":
    main()
