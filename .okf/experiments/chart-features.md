---
type: Experiment Results
title: Chart feature extraction (ROCKET and echo state network)
description: ROCKET and an echo state network against plain indicators and the app's big-move model; the echo state network now feeds the big-move chance, nothing helped direction
tags: [evaluation, features]
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-12-08T08:33:29Z }
---

User asked (2026-12-07) to try step 2 ("denoise and extract features") of a 7-step pipeline from community posts. The user then said to use it (2026-12-07), so the echo state network is now part of the served big-move chance.

# Setup

311 current S&P 500 stocks, daily closes 2021-2026, one sample every 5 days, enter next close, hold 5 days. Train 2021-2023, settings picked on 2024, test 2025-2026 (95 dates). Same ridge classifier for every feature set. ROCKET (1,000 random kernels) and an echo state network (100 units) written in numpy, 3 seeds, input = last 64 daily returns. Baseline = 13 chart indicators.

# Results (test, mean daily AUC)

| Features | Big move (top 20% of the day) | Beats the median stock |
|---|---|---|
| 20-day volatility alone | 0.671 | 0.508 |
| 13 indicators | 0.695 | 0.501 |
| ROCKET | 0.701 | 0.498 |
| Echo state network | **0.707** | 0.502 |
| All together | 0.703 | 0.499 |

- Pass rule fixed before the run (big move: at least +0.01 over indicators, t >= 2, positive in 2025 and 2026): **only the echo state network passed** (+0.012, t 8.3; 2025 +0.016, 2026 +0.008, shrinking)
- Direction: nothing passed, all about 0.50 (see [Direction prediction](/experiments/direction-prediction.md))

# Against the app's model, and what ships

Test on `planwise.db` prices, 500 stocks, 2025-03 to 2026-11 (86 dates). Rule fixed first: +0.01 AUC over the app's model, t >= 2, better in both years.

| Served number | AUC | 2026 only |
|---|---|---|
| Old big-move model | 0.696 | 0.722 |
| **Order from old model + echo state network, percentages from the old model (ships)** | **0.717** (+0.021, t 13.1) | 0.742 |
| Control: 9 indicators on the same new data, no network | 0.690 | |

- The control shows the gain is not just newer training data
- **The network only changes who gets which number:** stocks are ranked by the two models together and receive the old model's percentages in that order (floor 5%, the old model has a 0% step). Highest chances, 2026: 5 a day shown 68%, moved big 63%; 20 a day shown 61%, real 59% (old model 68/62 and 61/56; 2025: 64/69 and 54/58). The lowest fifth is over-stated (12% shown, 5% real)
- Dropped: mapping the average to its own percentage (shown 80%, real 64% for the top 5 in 2026, because the network's level rises with market volatility), also with the day's mean fixed at 20% (77%). This design was chosen after seeing 2026, so 2026 is not a clean test of it; it has nothing fitted
- Old and new `pipeline.rank` give the same stocks, scores and Top list on the same prices (checked 2026-12-07): only `bigmove_p` differs, so the network cannot change what following the Top 5 earns
- Code: `pipeline/bigmove_esn.py` (numpy), `models/bigmove_esn.npz`, `experiments/bigmove_esn_train.py`, `tests/test_bigmove_esn.py` · `pipeline/rank.py` calls `blend`; without the file the old number is served · `pipeline/bigmove.py` is unchanged, so the GEPA experiment still uses the old model
- Limits: the network was trained on 311 current S&P 500 stocks, 2021-2024, from a yfinance download that is not in the repo (retraining needs `--history`); survivors only
