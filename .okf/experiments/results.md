---
type: Experiment Results
title: Model experiment results
description: Numbers from the two runs behind the big-move badge (single runs, no CI); older tests of retired models were removed
tags: [evaluation]
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-11-30T09:00:00Z }
---

Only the two experiments that still matter are kept. Every up/down test is in [Direction prediction](/experiments/direction-prediction.md).

# A: Probability model, chart + news (2026-11-02, `Backend/experiments/prob_model.py`)

331 stocks (Benzinga tickers with Yahoo prices, survivors only), 780,360 stock-days, 386,130 headlines scored by a news model · features: 10 chart indicators (1/5/20/60-day return, 5/20-day volatility, distance from 50-day average, RSI, MACD, volume vs 20-day average) + 7 news features (headline count today and 5 days, mean news score today and 5 days, dictionary score, share negative/positive), all relative to the day's median stock · targets: beat1/beat5 = return above that day's median over 1/5 days from the next close · big5 = |5-day return − day median| in the day's top 20% (base 20%) · logistic / gradient boosting / small NN (32,16; 15 epochs, not fully converged), train 2011–16, calibrate on 2017 (isotonic), test 2018–mid 2020 (219,775 rows)

| Target | Features | Test AUC 2018 / 2019 / 2020 | Brier skill |
|---|---|---|---|
| beat1 (direction vs market, 1 day) | chart | 0.50 / 0.50 / 0.52 | ≈ 0 |
| beat1 | news | 0.50 / 0.50 / 0.50–0.51 | ≈ 0 |
| beat5 | chart+news | 0.50–0.51 / 0.50–0.51 / 0.51 | ≈ 0 |
| big5 (big move) | chart | 0.67–0.69 / 0.72–0.73 / 0.73–0.75 | +0.08 to +0.10 |
| big5 | news only | 0.51 / 0.51–0.52 / 0.51–0.53 | ≈ 0 |
| big5 | chart+news | 0.67–0.69 / 0.72–0.73 / 0.73–0.75 | +0.09 to +0.10 |

**Direction: no usable probability (AUC 0.50–0.52); the NN is no better than logistic; news adds nothing. Big move: a real, stable, well-calibrated signal, but it comes from chart (volatility history), news adds about +0.001 AUC.** Calibration of P(big move), gradient boosting chart+news, ten equal groups (predicted → actual): 0.045→0.054 · 0.082→0.084 · 0.101→0.104 · 0.122→0.124 · 0.149→0.148 · 0.182→0.176 · 0.236→0.214 · 0.292→0.265 · 0.390→0.334 · **0.557→0.494** (top group actual by year 0.503 / 0.537 / 0.462 vs base 0.20; slightly over-confident at the top) · social sentiment not used (no history, see [Data sources](/architecture/data-sources.md))

# B: Big-move model retrained on current S&P 500 (2026-11-03, CPU, `Backend/experiments/bigmove_train.py`)

497 current S&P 500 stocks (survivors only), yfinance adjusted prices 2016-06 to 2026-11-02, 1.2M stock-days · target big5 as in section A (base 20%) · 10 chart features relative to the day's median · gradient boosting, train 2017–2021, isotonic calibration on 2022, 14-day gaps, test 2023 to 2026-10 (473,732 rows) · sklearn 1.9.1

| Check | Result |
|---|---|
| Test AUC (2023 / 2024 / 2025 / 2026) | **0.674** (0.646 / 0.672 / 0.668 / 0.714) |
| Baseline: rank by 20-day volatility only | 0.663 |
| Control: trained on shuffled labels | 0.532 |
| Brier skill | +0.071 |
| Top decile predicted → actual | 0.458 → 0.456 (base 0.201) |

The model beats the volatility rule by only ~0.01 AUC: the signal is "volatile stocks stay volatile". Calibration is good across all ten groups (lowest groups slightly over-predict: 0.113 → 0.096). A first run with sklearn 1.6.1 gave the same numbers (AUC 0.6737) and was replaced to match the backend's sklearn. No news features, no direction. This is the model served by the app ([Scoring](/architecture/scoring.md)).

Follow-up: [Verification layer](/project/verification-layer.md)
