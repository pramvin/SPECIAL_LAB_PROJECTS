"""GEPA experiment: scores and week-block confidence intervals. Pure numpy/pandas, no LLM.

Case score used by GEPA is `1 - (p - y)^2` (higher is better). Confidence intervals resample whole weeks,
because stocks of the same week share the market and are not independent (PLAN.md section 8).
"""
from __future__ import annotations

from typing import Callable, Sequence

import numpy as np
import pandas as pd


def case_score(p: float, y: int) -> float:
    return 1.0 - (float(p) - float(y)) ** 2


def brier(p: Sequence[float], y: Sequence[int]) -> float:
    """Mean squared error of the probabilities; lower is better. A constant 0.5 on 50/50 labels gives 0.25."""
    p, y = np.asarray(p, dtype=float), np.asarray(y, dtype=float)
    if p.shape != y.shape or p.size == 0:
        raise ValueError("p and y must be non-empty and the same length")
    return float(np.mean((p - y) ** 2))


def auc(score: Sequence[float], y: Sequence[int]) -> float:
    """Chance that a random positive case gets a higher score than a random negative one (ties count half).

    Returns nan when only one class is present.
    """
    score = pd.Series(np.asarray(score, dtype=float))
    y = np.asarray(y, dtype=int)
    n_pos = int(y.sum())
    n_neg = int(y.size - n_pos)
    if y.size != len(score) or n_pos == 0 or n_neg == 0:
        return float("nan")
    ranks = score.rank(method="average").to_numpy()
    return float((ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def block_bootstrap(blocks: dict, stat: Callable[..., float], n_boot: int = 2000, seed: int = 0,
                    alpha: float = 0.05) -> dict:
    """Resample whole blocks (weeks) with replacement and recompute `stat` on the pooled arrays.

    `blocks` maps a week key to a tuple of equal-length arrays (for example p of arm A, p of arm B, labels);
    `stat(*pooled_arrays)` returns a number. Draws where `stat` is nan are dropped (and counted).
    """
    keys = sorted(blocks)
    if len(keys) < 2:
        raise ValueError("need at least two blocks")
    columns = len(blocks[keys[0]])
    pooled = lambda picked: [np.concatenate([np.asarray(blocks[k][c]) for k in picked]) for c in range(columns)]  # noqa: E731
    point = stat(*pooled(keys))
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(n_boot):
        picked = [keys[j] for j in rng.integers(0, len(keys), len(keys))]
        value = stat(*pooled(picked))
        if not np.isnan(value):
            draws.append(value)
    if not draws:
        raise ValueError("every bootstrap draw was undefined")
    lo, hi = np.quantile(draws, [alpha / 2, 1 - alpha / 2])
    return {"point": float(point), "lo": float(lo), "hi": float(hi), "draws": len(draws), "dropped": n_boot - len(draws)}


def by_week(cases, *columns) -> dict:
    """Group per-case columns into week blocks: `columns` are lists aligned with `cases`."""
    blocks: dict = {}
    for i, case in enumerate(cases):
        slot = blocks.setdefault((case.split, case.week), [[] for _ in columns])
        for c, col in enumerate(columns):
            slot[c].append(col[i])
    return {k: tuple(np.asarray(v) for v in vals) for k, vals in blocks.items()}
