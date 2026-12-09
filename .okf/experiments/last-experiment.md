---
type: Experiment Results
title: Last experiment (simple models and exit methods)
description: "Time-split logistic, boosting and meta models plus ATR, Chandelier, Bollinger and momentum exits, all failed on 2023-2026"
tags: [evaluation, decision]
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-12-08T14:07:19Z }
---

Run 2026-12-08 from community advice the user sent, announced by the user as the **last experiment** at the time (the user later asked for the [buy-signal pipeline](/experiments/buy-signal-pipeline.md)). Data: Yahoo OHLCV 2015 to 2026-12-07, current members buyable only after joining (delisted stocks missing). Walk-forward by year, 19 change-only features, buy the next open, hold at most 10 days, 5 stocks, 0.1% per side. Pass rules written before the run. The script is not in the repo.

# Models (label: up after the hold), choose on 2019-2022, judge on 2023-2026

| | Buys that went up (all stocks 54.1%) | $1,000 |
|---|---|---|
| Logistic | 52.2% | $1,599 |
| Boosting (chosen) | 54.5% | $1,500 |
| Meta over both | 52.7% | $1,476 |
| SPY | | $1,971 |

**Failed:** needed 3 points above all stocks and more money than SPY; it beat only 67% of random 5-stock runs.

# Exits on the chosen model's buys, 2023-2026 (holding 10 days: $1,500, worst fall -31%)

- Stop 2x ATR with target 1x to 3x: $1,255 to $1,300 · Chandelier 2x / 3x ATR: $1,115 / $1,300 · upper Bollinger: $1,371
- Below EMA10: $918 · MACD turns down: $1,101 · stop 1% target 2%: $786 · 10% trailing: $1,304
- **Every method earned less than holding**, on random buys too. The best on 2019-2022 (stop 2x ATR, target 1x, $1,557 vs $1,306 held) failed later
- Not tested: option-chain (0.3 delta) targets, no past option data

# Shorting and margin (user asked after the run)

Same boosting scores; short the 5 lowest; x2 = positions worth twice the account (long and short split it). No interest or borrow fee.

| $1,000 | 2019-2022 | 2023-2026 | Worst fall 2023-2026 |
|---|---|---|---|
| Long only x1 | $1,306 | $1,501 | -31% |
| Long only x2 | $1,320 | $1,840 | -56% |
| Long + short x1 | $771 | $808 | -33% |
| Long + short x2 | $565 | $595 | -58% |
| SPY | $1,591 | $1,971 | -19% |

The shorted stocks **rose** on average (+0.64% and +0.47% per 10 days), so shorting lost money; the model beat only 38% and 40% of random long/short picks.
