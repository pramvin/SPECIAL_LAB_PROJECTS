"""Train the echo state half of the big-move chance and test the shipped average against the old model.

Run from Backend/:  .venv/bin/python -m experiments.bigmove_esn_train --history closes.pkl [--save]

`--history` is a wide table of adjusted daily closes (index = date, columns = ticker; .pkl or .csv),
used only up to 2024-12-31. The test reads the prices in `planwise.db` read-only (2025 onwards) and
scores exactly what `pipeline.rank` serves. Pass rule: +0.01 mean daily AUC over the old model,
t >= 2, and better in both 2025 and 2026. `--save` writes `models/bigmove_esn.npz`.
"""
import argparse
import os
import sqlite3

import numpy as np
import pandas as pd

from pipeline import bigmove, bigmove_esn
from pipeline.bigmove_features import big_move_label

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UNITS, SEEDS, LAMBDAS, STEP = 100, (0, 1, 2), (10, 100, 1000, 10000), 5


def samples(close: pd.DataFrame, dates) -> tuple[pd.MultiIndex, np.ndarray, np.ndarray]:
    """(date, ticker) rows with a full return window and a known label."""
    y = big_move_label(close)
    r = close.pct_change(fill_method=None)
    index, windows = [], []
    for d in dates:
        t = close.index.get_loc(d)
        w = r.iloc[t - bigmove_esn.WINDOW + 1:t + 1].dropna(axis=1)
        names = [n for n in w.columns if (d, n) in y.index]
        index += [(d, n) for n in names]
        windows.append(w[names].to_numpy().T)
    ix = pd.MultiIndex.from_tuples(index)
    return ix, np.vstack(windows).astype(np.float32), y.reindex(ix).to_numpy(np.float32)


def daily_auc(score, y, ix) -> pd.Series:
    df = pd.DataFrame({"d": ix.get_level_values(0), "s": score, "y": y})
    df["rank"] = df.groupby("d").s.rank()
    n1, n = df.groupby("d").y.sum(), df.groupby("d").size()
    return ((df["rank"] * df.y).groupby(df.d).sum() - n1 * (n1 + 1) / 2) / (n1 * (n - n1))


def network(seed: int):
    g = np.random.default_rng(seed)
    a = g.standard_normal((UNITS, UNITS))
    a *= 0.9 / np.max(np.abs(np.linalg.eigvals(a)))  # spectral radius 0.9: old inputs fade out
    return a.astype(np.float32), g.uniform(-0.5, 0.5, (2, UNITS)).astype(np.float32)


def ridge(s, y, lam):
    mu, sd = s.mean(0), s.std(0) + 1e-9
    z = ((s - mu) / sd).astype(np.float64)
    w = np.linalg.solve(z.T @ z + lam * np.eye(z.shape[1]), z.T @ (y - y.mean()))
    return mu, sd, w.astype(np.float32)


def train(history: pd.DataFrame) -> dict:
    dates = [d for d in history.index[bigmove_esn.WINDOW + 1:-6:STEP] if d <= pd.Timestamp("2024-12-31")]
    ix, windows, y = samples(history, dates)
    scale = float(windows.std())
    day = ix.get_level_values(0)
    early, late = np.asarray(day < pd.Timestamp("2023-12-20")), np.asarray(day >= pd.Timestamp("2024-01-01"))
    parts = {k: [] for k in ("reservoir", "inputs", "mu", "sd", "w")}
    for seed in SEEDS:
        a, i = network(seed)
        s = bigmove_esn.states(windows / scale, a, i)

        def val_auc(lam):
            mu, sd, w = ridge(s[early], y[early], lam)
            return daily_auc((s[late] - mu) / sd @ w, y[late], ix[late]).mean()

        mu, sd, w = ridge(s, y, max(LAMBDAS, key=val_auc))
        for k, v in zip(parts, (a, i, mu, sd, w)):
            parts[k].append(v)
    print(f"trained on {len(y)} rows up to {day.max().date()}")
    return {"scale": np.float32(scale), "base": np.float32(y.mean()), **{k: np.stack(v) for k, v in parts.items()}}


def test(model: dict, db: str) -> None:
    """Print the comparison of what is shipped against the old model."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    q = pd.read_sql("SELECT ticker, date, close, volume FROM prices", con)
    con.close()
    q["date"] = pd.to_datetime(q["date"])
    close = q.pivot(index="date", columns="ticker", values="close").sort_index()
    volume = q.pivot(index="date", columns="ticker", values="volume").sort_index()
    ix, windows, y = samples(close, close.index[bigmove_esn.WINDOW + 1:-6:STEP])
    old = bigmove.score_all(bigmove.load_bundle(), close, volume).reindex(ix).to_numpy()
    have = ~np.isnan(old)
    ix, windows, y, old = ix[have], windows[have], y[have], old[have]
    both = old + bigmove_esn.predict(model, windows)
    new, day = np.empty(len(old)), ix.get_level_values(0)
    for d in day.unique():
        at = np.flatnonzero(day == d)
        new[at] = bigmove_esn.reshuffle(both[at], old[at])
    a, b = daily_auc(old, y, ix), daily_auc(new, y, ix)
    d = b - a
    t = d.mean() / (d.std() / np.sqrt(len(d)))
    by_year = d.groupby(d.index.year).mean()
    print(f"test {a.index.min().date()}..{a.index.max().date()}, {len(a)} dates, {len(y)} rows")
    print(f"old AUC {a.mean():.4f} | shipped AUC {b.mean():.4f} | diff {d.mean():+.4f} t {t:.2f} "
          f"| by year {by_year.round(4).to_dict()}")
    print("PASS" if d.mean() >= 0.01 and t >= 2 and (by_year > 0).all() else "FAIL")
    # the number on screen must stay honest where it is highest
    for year in (2025, 2026):
        q = pd.DataFrame({"d": day, "old": old, "new": new, "y": y})[day.year == year]
        for name in ("old", "new"):
            for k in (5, 20):
                top = q.sort_values(name, ascending=False).groupby("d").head(k)
                print(f"{year} {name}: {k} highest a day shown {top[name].mean():.1%}, moved big {top.y.mean():.1%}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", required=True)
    parser.add_argument("--db", default=os.path.join(BACKEND, "planwise.db"))
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    if args.history.endswith(".csv"):
        history = pd.read_csv(args.history, index_col=0, parse_dates=True)
    else:
        history = pd.read_pickle(args.history)
    history.index = pd.to_datetime(history.index).tz_localize(None).normalize()
    model = train(history.drop(columns="SPY", errors="ignore").dropna(axis=1, how="all"))
    test(model, args.db)
    if args.save:
        np.savez_compressed(bigmove_esn.MODEL_PATH, **model)
        print("saved", bigmove_esn.MODEL_PATH)


if __name__ == "__main__":
    main()
