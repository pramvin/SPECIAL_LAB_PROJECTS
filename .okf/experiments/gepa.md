---
type: Experiment
title: GEPA self-improving chart analyst
description: "Offline test: can an LLM learn lessons from real outcomes? Big moves: only matches the big-move tool. Direction and buy-signal filter: coin flips (test AUC 0.494, 0.482)"
tags: [experiment, gepa, llm]
status: deprecated
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-12-09T05:00:00Z }
---

# Setup

- **Dropped (user, 2026-12-09): the code, tests, plan and Kaggle notebook were deleted; they are in git history (commit `2f70851`).** The results below stay as a record · it was never in the app
- Task P: chance the stock's gap vs the median stock is in the day's top 20%
- The LLM reads 5 tools: chart + indicators, the big-move model (trained 2017–2021, so all cases are out of sample), median-stock comparison, market backdrop, SEC 8-K filings known before the entry open
- GEPA learns only a "lessons" text; held-out arms: A0 no lessons, A1 learned, C3 constant, C4 big-move tool alone

# Big moves (task P), 2026-12-07, Qwen3.8-27B on Kaggle

Real class share in training (`--no-balance`), 150 validation cases, budget 600, 100 test cases (19 big moves):

| Arm | AUC | Brier |
|---|---|---|
| A0 | 0.718 | 0.135 |
| A1 | 0.779 | 0.132 |
| C4 | 0.782 | 0.131 |
| C3 | 0.500 | 0.154 |

- A1 minus A0 AUC **+0.061** (95% +0.021 to +0.104); Brier -0.002 (interval includes 0)
- A1 minus C4 AUC -0.002 (-0.017 to +0.005): **no better than the tool alone**
- The winning lessons say: use the big-move number, do not adjust it for chart stories
- Validation scores for the 4 lesson texts: 0.846 (none), 0.834, **0.848**, 0.847
- Limits: one run, one seed. These look like the same 100 test cases as the first run (8B, balanced training, 150 calls: A1 0.605, A0 0.698), so they were used twice. Model, class share and validation size changed together
- Plan's gate for task P (A1 above A0, interval above 0) is met on 100 cases, but the plan asked for 240, so it is not a formal pass
- Not run: shuffled-label control

# Direction (task D), 2026-12-08: no skill

Will the stock beat the median stock over the next 5 trading days? Offline only (user, 2026-12-07); the app makes no direction claim.

- Same model; 600 calls, 150 validation cases, started from a technical analysis checklist (written before the run)
- Validation: checklist 0.748, learned texts 0.749, 0.749, 0.7503; a constant 0.50 scores 0.750
- Test, 300 cases (150 yes), learned text (relative strength first, answers in 0.40 to 0.60):

| Arm | AUC | Brier |
|---|---|---|
| Learned text | 0.494 (95% 0.425 to 0.561) | 0.252 |
| Constant 0.50 | 0.500 | 0.250 |

- **A coin flip.** The reading rule fixed before the run (interval above 0.50) is not met, so the other 660 test cases stay unopened
- Limits: one run, one seed; 300 cases cannot rule out a very small edge. Only the learned text was tested (user: skip the other arms)
- The test ran after learning, from the lesson text copied off the first run's screen (that run's own test was lost to Kaggle's idle shutdown)

# Take or skip a buy signal (2026-12-08): not passed

Chosen by the user after rejecting the first trading question (next resistance before next support?: no entry signal, distances alone predicted).

- Signals (thresholds are our own): bounce at support, breakout with 1.5x volume, first pullback to the 20-day average. Buy next open, stop under the level, target 2x the risk, 10 days
- The model also read Tool 6 (support/resistance, trend, candles, moving averages, stochastic, ADX), as text only. Train signals 3,824 (3,091 bounces)
- "Take" = the third with the highest probability. **Pass rule, fixed before the run:** it beats all signals AND the third picked by a logistic regression on the same numbers, both 95% week-bootstrap intervals above 0
- Learning (budget 450): **nothing beat the starting checklist** (validation 0.852, then 0.847, 0.840), so the test judged that checklist
- Saved replies checked (2026-12-09, all 600 matched to cases): the model used only 8 distinct values (0.18 or 0.22 in 468). The checklist applied in code (vague rules given our own thresholds) scores AUC 0.444, so following it exactly would not have helped. Correlation model vs code 0.63. Some of 8 read replies misstate the numbers

Test, 600 signals (153 reached the target):

| Arm | AUC | Brier | Best third, per trade |
|---|---|---|---|
| LLM + checklist | 0.482 (95% 0.419 to 0.544) | 0.194 | -0.62% |
| Logistic regression, no LLM | 0.609 | 0.186 | +0.30% |
| Constant | 0.500 | 0.190 | all signals -0.34% |

- LLM third minus all: -0.28% (-1.08 to +0.41). Minus the regression's third: -0.92% (-1.91 to +0.18). **Not passed**
- LLM AUC minus regression AUC -0.127 (-0.208 to -0.044): the LLM ranks worse than the formula
- Not tested: whether the regression's +0.30% beats taking everything. Do not claim it makes money
- Limits: one run, one seed; returns after 0.2% cost


# Side findings (exploratory, not tests)

- Stocks 56–70 trading days after earnings move big 31% of the time vs 20% overall; the big-move model misses this (about +0.013 AUC if added)
- No free history of news or social posts; they would need forward logging
