---
type: Experiment
title: GEPA self-improving chart analyst
description: "Offline test: can an LLM learn lessons from real outcomes? Big moves: only matches the big-move tool. Direction: a coin flip (test AUC 0.494)"
tags: [experiment, gepa, llm]
status: draft
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-12-08T07:28:31Z }
---

# Setup

- Plan and pass rule: `specs/gepa-experiment/PLAN.md` · code: `Backend/experiments/gepa/` · **Proposal**, not in the app, nothing committed
- Task P: chance the stock's gap vs the median stock is in the day's top 20%
- The LLM reads 5 tools: chart + indicators, the big-move model (trained 2017–2021, so all cases are out of sample), median-stock comparison, market backdrop, SEC 8-K filings known before the entry open
- GEPA learns only a "lessons" text (`learn.py`); held-out arms: A0 no lessons, A1 learned, C3 constant, C4 big-move tool alone

# Latest result (2026-12-07, Qwen3.8-27B on Kaggle)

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

- Same model; 600 calls, 150 validation cases, started from `Backend/experiments/gepa/ta_skill.txt` (a technical analysis checklist, written before the run)
- Validation: checklist 0.748, learned texts 0.749, 0.749, 0.7503; a constant 0.50 scores 0.750
- Test, 300 cases (150 yes), learned text `Backend/experiments/gepa/ta_learned_d.txt` (relative strength first, answers in 0.40 to 0.60):

| Arm | AUC | Brier |
|---|---|---|
| Learned text | 0.494 (95% 0.425 to 0.561) | 0.252 |
| Constant 0.50 | 0.500 | 0.250 |

- **A coin flip.** The reading rule fixed before the run (interval above 0.50) is not met, so the other 660 test cases stay unopened
- Limits: one run, one seed; 300 cases cannot rule out a very small edge. Only the learned text was tested (user: skip the other arms)
- The test ran after learning, from the lesson text copied off the first run's screen (that run's own test was lost to Kaggle's idle shutdown)

# Take or skip a buy signal (running, 2026-12-08)

The user chose this (a filter on three signals) after rejecting the first trading question (is the next resistance reached before the next support?: no entry signal, distances alone predicted). No result yet.

- Signals (`find_setups` in `Backend/experiments/gepa/chart.py`, thresholds are our own): bounce at support, breakout with 1.5x volume, first pullback to the 20-day average. Buy next open, stop under the level, target 2x the risk, 10 days
- The model also reads Tool 6 (support/resistance with turn counts, trend, candles, moving averages, stochastic, ADX), as text only
- Signals: train 3,824 (3,091 bounces), val 1,787, test 2,062; 600 of them are tested. Train: target first 24%, average +0.28% a trade after 0.2% cost, about the same as buying at random
- "Take" = the third with the highest probability. **Pass rule, fixed before the run:** that third beats all signals AND beats the third picked by a logistic regression on the same numbers, both 95% week-bootstrap intervals above 0
- Limit: with 600 trades only a gain of about 0.7% a trade or more can show
- Starts from `ta_chart_skill.txt`; budget 450, 150 validation. Running in the Kaggle **editor session** since 2026-12-08 (user's call: the saved Version #6 sat in the queue for 2 h and was cancelled). No persistence: read the result on screen (cell 5) before the session ends; the learned lessons print before the test

# Rerun notes

- Kaggle: `kaggle_upload/gepa_kaggle.ipynb` + private dataset `gepa-bundle` · use Save Version > Save & Run All, even if it queues for over an hour (interactive sessions were lost twice: network, then idle shutdown) · 5 h on T4 x2, task P output is in version 1, the direction test in version 4 (`gepa_result.zip`, neither downloaded) · `learn.py --test-only --seed-file` tests a given lesson text without learning (about 2 h for 300 cases)
- The lesson writer must have thinking off (Qwen3.8-27B spent all tokens thinking and returned nothing); the notebook writes the current `learn.py` over the older one in the bundle
- The big-move model needs `scikit-learn==1.9.1` · `gepa` is not in the venv (tests use `GEPA_SRC`)

# Side findings (exploratory, not tests)

- Stocks 56–70 trading days after earnings move big 31% of the time vs 20% overall; the big-move model misses this (about +0.013 AUC if added)
- No free history of news or social posts; they would need forward logging
