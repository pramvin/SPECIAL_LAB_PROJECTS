---
type: Experiment Results
title: Buy-signal research pipeline
description: "Offline rule vs Random Forest vs XGBoost on S&P 500 2015-2026: all 9 failed, also with the WIKI fill; dropped, code moved out of the repo"
tags: [evaluation, audit]
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-12-09T05:00:00Z }
---

Built 2026-12-08 at the user's request, offline only, never used by the app. **Dropped (user, 2026-12-09):** code, tests, reports and the 1.8 GB of data left the repo. They sit outside git in `~/Desktop/planwise-research-archive/` (the data licences forbid publishing them). The report names below are folders in that archive.

# Method comparison with the WIKI fill (`reports/full_v3_wiki/`)

Hold 5 / 21 / 63 sessions, 10 bps per side. Pass rule fixed before the first run: **0 of 9 passed**, also before the fill (`full_v2/`). Biased test years already seen, so not evidence of anything.

| Walk-forward 2019-2026, per year | 5 | 21 | 63 |
|---|---|---|---|
| SPY buy and hold | 16.1% | 16.1% | 16.1% |
| All stocks equally | 14.3% | 14.1% | 14.0% |
| Rule | 7.8% | 9.9% | 11.0% |
| Random Forest | 6.7% | 14.1% | 10.4% |
| XGBoost | 3.3% | 8.7% | 14.9% |

# Diagnostics (2026-12-09, nothing tuned)

- No model shown better than equal weight; every method has a lower Sharpe · models swing 1.5-1.7x as much as SPY
- Daily AUC 0.506-0.517, barely or not above 0.5 after 9 tries
- Buy thresholds carry badly into the next year: median 0 to 290 stocks bought a day
- XGBoost 63 is not evidence: behind equal weight without 2020, a year with AUC 0.46
- Only lead: at 63 days the top fifth beats the bottom among similar-volatility stocks · test on new data, not this
- WIKI rows were 4-17% of training per fold, **none** in test prices or lookbacks

# Margin 2x (user asked, 2026-12-09)

Simulated from the saved curves, reset to 2x daily, interest 6% a year (an assumption). Walk-forward: SPY 16.1% to 21.7% a year, worst fall -34% to -59% · no method beats SPY at 2x, every Sharpe falls · without the daily reset most 2x books would have had a margin call in March 2020.

# Left behind

- The signal-filter code (regime, BUY / NEUTRAL / AVOID) was built and never run for results
- Data from 2026-12-08 on was kept as an untouched final test and never opened
