"""Echo state network half of the big-move chance (numpy only).

An echo state network is a small fixed random network that reads the last 64 daily returns in order;
only a linear layer on top is trained. The network only changes the ORDER of the stocks: they are ranked by the
average of the two models, and the percentages shown stay the original model's (`pipeline/bigmove.py`, unchanged),
because mapping the average to its own percentage over-stated the highest ones. Training code and the same `states` function:
`experiments/bigmove_esn_train.py`. The model file is optional: without it the original chance is kept.
"""
import os

import numpy as np

WINDOW = 64
LEAK = 0.3
FLOOR = 0.05  # the original model has a 0% step; no stock is shown as impossible
MODEL_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "bigmove_esn.npz"
)


def states(windows: np.ndarray, reservoir: np.ndarray, inputs: np.ndarray) -> np.ndarray:
    """(rows, WINDOW) scaled returns -> (rows, 2 * units): the last state and the mean state."""
    x = windows.astype(np.float32)
    s = np.zeros((len(x), len(reservoir)), np.float32)
    total = np.zeros_like(s)
    for t in range(x.shape[1]):
        u = np.stack([x[:, t], np.abs(x[:, t])], axis=1)
        s = (1 - LEAK) * s + LEAK * np.tanh(u @ inputs + s @ reservoir.T)
        total += s
    return np.hstack([s, total / x.shape[1]])


def predict(model: dict, windows: np.ndarray) -> np.ndarray:
    """Chance of a big move for each row of raw daily returns, averaged over the networks in the file."""
    x = windows / model["scale"]
    each = [model["base"] + (states(x, a, i) - mu) / sd @ w
            for a, i, mu, sd, w in zip(model["reservoir"], model["inputs"], model["mu"], model["sd"], model["w"])]
    return np.clip(np.mean(each, axis=0), 0.0, 1.0)


def reshuffle(score: np.ndarray, chances: np.ndarray) -> np.ndarray:
    """Give the highest `score` the highest of `chances`, and so on down."""
    out = np.empty(len(chances))
    out[np.argsort(score, kind="stable")] = np.sort(chances)
    return np.maximum(out, FLOOR)


def load(path: str | None = None) -> dict | None:
    p = path or MODEL_PATH
    if not os.path.isfile(p):
        return None
    with np.load(p, allow_pickle=False) as f:
        return {k: f[k] for k in f.files}


def blend(probs: dict[str, float], close, model: dict | None) -> dict[str, float]:
    """Hand the same chances out again, ordered by the two models together, using closes up to the last row.

    A ticker without WINDOW + 1 complete recent closes keeps its original chance.
    """
    if not probs or model is None or len(close) < WINDOW + 1:
        return probs
    returns = close.iloc[-(WINDOW + 1):].pct_change(fill_method=None).iloc[1:]
    returns = returns[[t for t in probs if t in returns.columns]].dropna(axis=1)
    if returns.shape[1] == 0:
        return probs
    names = list(returns.columns)
    old = np.array([probs[t] for t in names])
    mine = dict(zip(names, reshuffle(old + predict(model, returns.to_numpy().T), old).tolist()))
    return {t: mine.get(t, p) for t, p in probs.items()}
