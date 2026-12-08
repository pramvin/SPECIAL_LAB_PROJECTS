"""GEPA experiment, step 2: let GEPA write the "lessons" part of the prompt from real outcomes.

Plan: specs/gepa-experiment/PLAN.md. Needs the `gepa` package (core has no dependencies). Run from Backend/:
    .venv/bin/python -m experiments.gepa.learn --task P --budget 150 --out runs/p1 [--fake]

What is learned: only the text under "Lessons learned" (component `lessons`). The question, the tools and the answer
format stay fixed, so GEPA cannot change the task. The first prompt (no lessons) is exactly the one from `run.py`.
GEPA proposes a new lessons text from 5 train cases at a time (what the model said and what really happened),
keeps the candidates that do well on a small validation set, and the best one is then tested ONCE on
held-out test cases against: the first prompt (A0), the big-move tool alone (C4, task P only) and a constant answer (C3).
`--seed-file` starts GEPA from a given lessons text (a skill) instead of an empty one; `--no-a0` skips A0.
`--test-only` learns nothing and only tests the `--seed-file` text (same test cases for the same `--test-n`).
Task T is a take/skip filter on buy signals. "Take" = the third of the test trades with the highest probability.
Its pass rule: that third earns more than taking every signal AND more than the third picked by a simple formula (C5).
Every model reply is cached on disk, so a stopped run continues where it stopped (same --out folder).
"""
from __future__ import annotations

import argparse
import json
import os
import time

import numpy as np
import requests

from experiments.gepa import cases as gc
from experiments.gepa import run as rn
from experiments.gepa import scoring as sc

SEED_LESSONS = "(none yet)"
LESSON_INTRO = "Lessons learned from real past outcomes (use them when they fit, ignore them when they do not):\n"

REFLECTION_TEMPLATE = """An assistant estimates a probability about one large US stock from numbers only. This is the lessons text it is currently given (it sits inside its instructions):
```
<curr_param>
```

Below are cases the assistant answered, what it said, and what REALLY happened afterwards:
```
<side_info>
```

Write a new lessons text for the assistant. Rules:
- Short: at most 150 words, as a few plain rules. Keep rules from the current text that still look right.
- General patterns only, built on the numbers the assistant sees (indicators, the big-move tool, the comparison with the median stock, the SEC filings and the days since the last earnings release). Never mention a company or a date.
- Say how a probability should move and by how much, for example "when X, answer about 0.35 instead of 0.20".
- Do not claim a rule from one case alone. If the cases show no clear pattern, say so and keep the lessons cautious.

Provide the new lessons within ``` blocks."""


def reflection_template(task: str) -> str:
    """The example numbers in the template are task P's; task D sits around 0.50 and task T around 0.24."""
    if task == "P":
        return REFLECTION_TEMPLATE
    if task == "D":
        return REFLECTION_TEMPLATE.replace("0.35 instead of 0.20", "0.55 instead of 0.50")
    return (REFLECTION_TEMPLATE.replace("0.35 instead of 0.20", "0.35 instead of 0.24")
            .replace("(indicators, the big-move tool", "(the signal type, the stop distance, support and resistance, "
                     "trend structure, candles, moving averages, indicators, the big-move tool")
            .replace("- Do not claim", "- Good trades must get higher numbers than bad ones; one number for every trade is useless.\n- Do not claim"))


def build_system(task: str, lessons: str) -> str:
    base = rn.TASKS[task]["system"]
    lessons = lessons.strip()
    return base if lessons in ("", SEED_LESSONS) else f"{base}\n\n{LESSON_INTRO}{lessons}"


def brief(text: str) -> str:
    """The case text without the list of closing prices (shorter for the reflection model)."""
    start = text.find("Recent closes")
    if start < 0:
        return text
    ends = [i for i in (text.find("\n\nTool 2", start), text.find("\n\nTool 3", start)) if i > 0]
    return text[:start].rstrip() + "\n(list of closing prices left out)" + (text[min(ends):] if ends else "")


def feedback(task: str, case: gc.Case, result: dict, p: float, score: float) -> str:
    spec = rn.TASKS[task]
    label = getattr(case, spec["label"])
    gap = f"its return minus the median stock's return: {case.excess_return * 100:+.1f}%"
    if task == "T":
        outcome = {"target": "YES, the price reached the target before the stop",
                   "stop": "NO, the price hit the stop first",
                   "time": "NO, neither level was reached in time"}[case.trade_exit]
        gap = f"the trade made {case.trade_return * 100:+.1f}%"
    elif task == "P":
        outcome = "YES, its next-5-day move WAS among the 20% largest of the week" if label else \
            "NO, its next-5-day move was NOT among the 20% largest of the week"
    else:
        outcome = "YES, it beat the median stock" if label else "NO, it did not beat the median stock"
    lines = [f"REAL OUTCOME: {outcome} ({gap})."]
    if result["valid"]:
        flat = sc.case_score(spec["base_rate"], label)
        lines.append(f"The assistant said {p:.2f} and scored {score:.2f} out of 1.00. Always saying {spec['base_rate']} would score {flat:.2f}.")
    else:
        lines.append(f"The assistant's reply was unusable ({result['error']}); it was scored as {p:.2f}.")
    if case.tool_bigmove is not None:
        lines.append(f"For reference: the big-move tool said {case.tool_bigmove:.2f}.")
    days = (case.tool_filings or {}).get("last_earnings_days")
    if days is not None:
        lines.append(f"The last earnings release was {days} trading days before the decision day.")
    return " ".join(lines)


class LessonsAdapter:
    """GEPA adapter: a candidate is {"lessons": text}; a data instance is one `Case`."""

    propose_new_texts = None  # GEPA reads this attribute: None means "use the default reflection prompt"

    def __init__(self, llm, task: str, workers: int = 1):
        self.llm, self.task, self.workers = llm, task, workers

    def evaluate(self, batch, candidate, capture_traces=False):
        from gepa.core.adapter import EvaluationBatch

        spec = rn.TASKS[self.task]
        results = rn.run_cases(self.llm, build_system(self.task, candidate["lessons"]), batch, self.workers)
        ps = [rn.used_p(r, spec["base_rate"]) for r in results]
        scores = [sc.case_score(p, getattr(c, spec["label"])) for p, c in zip(ps, batch)]
        traces = [{"case": c, "result": r, "p": p, "score": s} for c, r, p, s in zip(batch, results, ps, scores)]
        return EvaluationBatch(outputs=ps, scores=scores, trajectories=traces if capture_traces else None)

    def make_reflective_dataset(self, candidate, eval_batch, components_to_update):
        records = []
        for t in eval_batch.trajectories or []:
            r = t["result"]
            records.append({
                "Inputs": {"stock description": brief(t["case"].text)},
                "Generated Outputs": {"probability": t["p"], "reasoning": r["reason"] if r["valid"] else "(unusable reply)"},
                "Feedback": feedback(self.task, t["case"], r, t["p"], t["score"]),
            })
        return {name: records for name in components_to_update}


class OllamaReflector:
    """The model that writes new lessons: a local Ollama chat call with thinking OFF.

    Thinking was on first, but Qwen3.8-27B spent all 6000 tokens thinking and returned an empty reply, so GEPA skipped
    every round and learned nothing (Kaggle run, 2026-12-07)."""

    def __init__(self, model: str = rn.DEFAULT_MODEL, url: str = rn.DEFAULT_URL, num_ctx: int = 16384,
                 temperature: float = 0.7, max_tokens: int = 6000):
        self.model, self.url = model, url.rstrip("/")
        self.options = {"temperature": temperature, "num_ctx": num_ctx, "num_predict": max_tokens}

    def __call__(self, prompt) -> str:
        messages = prompt if isinstance(prompt, list) else [{"role": "user", "content": prompt}]
        body = {"model": self.model, "messages": messages, "stream": False, "think": False, "options": self.options}
        for attempt in range(2):
            try:
                reply = requests.post(f"{self.url}/api/chat", json=body, timeout=1800)
                reply.raise_for_status()
                return reply.json()["message"]["content"]
            except (requests.RequestException, KeyError, ValueError):
                if attempt:
                    raise
        raise RuntimeError("unreachable")


class FakeReflector:
    """For `--fake` and tests: returns a fixed lesson that changes with every call."""

    def __init__(self):
        self.calls = 0

    def __call__(self, prompt) -> str:
        self.calls += 1
        return f"```\nRule {self.calls}: when the big-move tool is above 0.40, answer about 0.40.\n```"


# ---------------------------------------------------------------------------
# Data sets and the final test
# ---------------------------------------------------------------------------

def pick_sets(cases: list[gc.Case], task: str, train_n: int, val_n: int, test_n: int, balance: bool = True):
    """Train (class-balanced for P, so a mini-batch holds some big moves), val spread over its weeks, test spread."""
    lab = rn.TASKS[task]["label"]
    train = [c for c in cases if c.split == "train"]
    if balance:
        yes, no = [c for c in train if getattr(c, lab)], [c for c in train if not getattr(c, lab)]
        k = min(len(yes), len(no))
        train = sorted(rn.spread(yes, k) + rn.spread(no, k), key=lambda c: c.id)
    train = rn.spread(train, train_n) if train_n else train
    val = rn.spread([c for c in cases if c.split == "val"], val_n)
    test = rn.spread([c for c in cases if c.split == "test" and (task != "P" or c.in_p_test)], test_n)
    return train, val, test


def stats(p, y) -> dict:
    p, y = np.asarray(p, dtype=float), np.asarray(y)
    return {"auc": sc.auc(p, y), "brier": sc.brier(p, y), "mean_score": float(np.mean(1 - (p - y) ** 2))}


def formula_control(train: list[gc.Case], test: list[gc.Case]) -> np.ndarray:
    """C5, the control for task T: a logistic regression on numbers the model also sees, fitted on all train signals."""
    import pandas as pd
    from sklearn.linear_model import LogisticRegression

    names = sorted({k for c in train for k in c.numbers})
    table = lambda cs: pd.DataFrame([c.numbers for c in cs]).reindex(columns=names).astype(float)  # noqa: E731
    x = table(train)
    mid, std = x.median(), x.std().replace(0, 1)
    scaled = lambda t: ((t.fillna(mid) - mid) / std).fillna(0)  # noqa: E731
    model = LogisticRegression(max_iter=2000).fit(scaled(x), [c.label_trade for c in train])
    return model.predict_proba(scaled(table(test)))[:, 1]


def top_third(p, returns) -> float:
    """Average return of the third with the highest p. Trades tied at the cut share the remaining places equally,
    so the order of the list (which is the order of time) never decides who gets in."""
    p, returns = np.asarray(p, dtype=float), np.asarray(returns, dtype=float)
    k = max(1, len(p) // 3)
    cut = np.sort(p)[::-1][k - 1]
    above, tied = p > cut, p == cut
    return float((returns[above].sum() + (k - above.sum()) * returns[tied].mean()) / k)


def final_test(llm, task: str, lessons: str, test: list[gc.Case], workers: int, a0: bool = True,
               train: list[gc.Case] | None = None) -> dict:
    """A0 (no lessons), A1 (the learned lessons), C4 (the big-move tool alone, P only), C3 (constant) on held-out cases."""
    spec = rn.TASKS[task]
    y = [getattr(c, spec["label"]) for c in test]
    arms = {}
    for name, text in ([("A0", SEED_LESSONS)] if a0 else []) + [("A1", lessons)]:
        res = rn.run_cases(llm, build_system(task, text), test, workers)
        arms[name] = np.array([rn.used_p(r, spec["base_rate"]) for r in res])
        arms[name + "_valid"] = sum(r["valid"] for r in res) / len(res)
    arms["C3"] = np.full(len(test), spec["base_rate"])
    if task == "P" and all(c.tool_bigmove is not None for c in test):  # it says how far, not which way
        arms["C4"] = np.array([c.tool_bigmove for c in test])
    if task == "T":
        arms["C5"] = formula_control(train, test)
    out = {"n": len(test), "positives": int(sum(y))}
    if task == "T":
        ret = [c.trade_return for c in test]
        out["returns"] = {"all signals": float(np.mean(ret)), "AI's best third": top_third(arms["A1"], ret),
                          "formula's best third": top_third(arms["C5"], ret)}
        weeks = sc.by_week(test, list(arms["A1"]), list(arms["C5"]), ret)
        out["pick_minus_all"] = sc.block_bootstrap(weeks, lambda a, _, r: top_third(a, r) - float(np.mean(r)), n_boot=2000)
        out["pick_minus_formula"] = sc.block_bootstrap(weeks, lambda a, b, r: top_third(a, r) - top_third(b, r), n_boot=2000)
    out.update({f"valid_rate_{name}": arms[f"{name}_valid"] for name in ("A0", "A1") if name in arms})
    for name in ("A0", "A1", "C3", "C4", "C5"):
        if name in arms:
            out[name] = stats(arms[name], y)
    blocks_ok = len({(c.split, c.week) for c in test}) >= 2
    if blocks_ok:
        blocks = sc.by_week(test, list(arms["A1"]), list(arms["A1"]), y)
        out["A1_auc_interval"] = sc.block_bootstrap(blocks, lambda a, _, yy: sc.auc(a, yy), n_boot=1000)
    for other in ("A0", "C4", "C5"):
        if blocks_ok and other in arms:
            blocks = sc.by_week(test, list(arms["A1"]), list(arms[other]), y)
            out[f"A1_minus_{other}_auc"] = sc.block_bootstrap(blocks, lambda a, b, yy: sc.auc(a, yy) - sc.auc(b, yy), n_boot=1000)
            out[f"A1_minus_{other}_brier"] = sc.block_bootstrap(blocks, lambda a, b, yy: sc.brier(a, yy) - sc.brier(b, yy), n_boot=1000)
    return out


def format_test(task: str, lessons: str, test_result: dict) -> str:
    f = lambda v: "n/a" if v is None or v != v else f"{v:.3f}"  # noqa: E731
    valid = ", ".join(f"{n} {test_result[f'valid_rate_{n}']:.0%}" for n in ("A0", "A1") if f"valid_rate_{n}" in test_result)
    lines = [f"task {task} | {test_result['n']} held-out test cases, {test_result['positives']} yes | valid answers {valid}",
             "arm   AUC     Brier   mean score   (Brier: lower is better)"]
    for name, label in (("A0", "first prompt"), ("A1", "learned lessons"), ("C4", "big-move tool alone"), ("C5", "simple formula, no AI"),
                        ("C3", "constant answer")):
        if name in test_result:
            s = test_result[name]
            lines.append(f"{name}    {f(s['auc'])}   {f(s['brier'])}   {f(s['mean_score'])}        {label}")
    if "A1_auc_interval" in test_result:
        ci = test_result["A1_auc_interval"]
        lines.append(f"A1 AUC 95% interval: {ci['lo']:.3f} to {ci['hi']:.3f} (0.500 = coin flip)")
    for key, ci in test_result.items():
        if key.startswith("A1_minus_"):
            lines.append(f"{key}: {ci['point']:+.3f} (95% interval {ci['lo']:+.3f} to {ci['hi']:+.3f}, resampling whole weeks)")
    if "returns" in test_result:
        lines.append("Average return per trade after 0.2% cost: "
                     + ", ".join(f"{k} {v * 100:+.2f}%" for k, v in test_result["returns"].items()))
    if "pick_minus_all" in test_result:  # the pass rule, fixed before the first run
        both = []
        for key, name in (("pick_minus_all", "AI's best third minus all signals"),
                          ("pick_minus_formula", "AI's best third minus the formula's best third")):
            ci = test_result[key]
            both.append(ci["lo"] > 0)
            lines.append(f"{name}: {ci['point'] * 100:+.2f}% per trade (95% interval {ci['lo'] * 100:+.2f}% to {ci['hi'] * 100:+.2f}%)")
        lines.append("PASS RULE (both differences have the whole 95% interval above 0): " + ("PASSED" if all(both) else "NOT PASSED"))
    lines.append("\nLearned lessons:\n" + lessons)
    return "\n".join(lines)


def learn(args, llm, reflector, seed: str, train, val) -> tuple[str, dict]:
    """GEPA from the seed text. Returns the best lessons text and the learning part of the summary."""
    import gepa

    t0 = time.time()
    result = gepa.optimize(
        seed_candidate={"lessons": seed}, trainset=train, valset=val,
        adapter=LessonsAdapter(llm, args.task, args.workers), reflection_lm=reflector,
        reflection_prompt_template=reflection_template(args.task), reflection_minibatch_size=args.minibatch,
        max_metric_calls=args.budget, run_dir=os.path.join(args.out, "gepa"), seed=0, use_merge=False)
    best = result.best_candidate["lessons"] if isinstance(result.best_candidate, dict) else str(result.best_candidate)
    summary = {"task": args.task, "budget": args.budget, "minutes": round((time.time() - t0) / 60, 1),
               "candidates": [c["lessons"] for c in result.candidates],
               "val_scores": [float(s) for s in result.val_aggregate_scores], "best_index": int(result.best_idx),
               "calls_used": result.total_metric_calls, "cache": {"hits": llm.hits, "new_calls": llm.misses}}
    print("candidates tried:", len(summary["candidates"]), "| val scores:", [round(s, 3) for s in summary["val_scores"]], flush=True)
    return best, summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--task", choices=sorted(rn.TASKS), default="P")
    parser.add_argument("--budget", type=int, default=150, help="GEPA budget: model calls on train/val cases")
    parser.add_argument("--minibatch", type=int, default=5)
    parser.add_argument("--train-n", type=int, default=0, help="0 = all train cases")
    parser.add_argument("--val-n", type=int, default=40)
    parser.add_argument("--test-n", type=int, default=60)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--db", default="planwise.db")
    parser.add_argument("--out", default="runs/gepa")
    parser.add_argument("--no-balance", action="store_true", help="keep the natural share of big moves in the train set")
    parser.add_argument("--seed-file", help="start GEPA from this lessons text instead of an empty one")
    parser.add_argument("--no-a0", action="store_true", help="do not run the empty prompt on the test cases")
    parser.add_argument("--test-only", action="store_true", help="no learning: test the --seed-file lessons as they are")
    parser.add_argument("--fake", action="store_true", help="no model: checks the plumbing only")
    args = parser.parse_args(argv)
    if args.test_only and not args.seed_file:
        parser.error("--test-only needs --seed-file")

    os.makedirs(args.out, exist_ok=True)
    if args.fake:
        inner, reflector = rn.FakeLLM(), FakeReflector()
    else:
        inner, reflector = rn.OllamaLLM(), OllamaReflector()
        try:
            inner.check()
        except RuntimeError as exc:
            raise SystemExit(str(exc))
    llm = rn.CachedLLM(inner, os.path.join(args.out, f"replies-{args.task}-{inner.model.replace(':', '_')}.jsonl"))
    build = gc.build_trade_cases if args.task == "T" else gc.build_cases
    cases = build(gc.load_prices(args.db), filings=gc.load_filings(args.db))
    train, val, test = pick_sets(cases, args.task, args.train_n, args.val_n, args.test_n, balance=not args.no_balance)
    print(f"train {len(train)} | val {len(val)} | test {len(test)} cases | budget {args.budget} calls", flush=True)

    seed = SEED_LESSONS
    if args.seed_file:
        with open(args.seed_file, encoding="utf-8") as fh:
            seed = fh.read().strip()
    if args.test_only:
        best, summary = seed, {"task": args.task, "test_only": True}
    else:
        best, summary = learn(args, llm, reflector, seed, train, val)
        print("Learned lessons (printed now in case the test is cut off):\n" + best, flush=True)
    test_result = final_test(llm, args.task, best, test, args.workers, a0=not args.no_a0, train=train)
    summary["test"] = test_result
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1, default=float)
    report = format_test(args.task, best, test_result)
    with open(os.path.join(args.out, "report.txt"), "w", encoding="utf-8") as fh:
        fh.write(report)
    print(report)


if __name__ == "__main__":
    main()
