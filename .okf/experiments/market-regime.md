---
type: Experiment Results
title: Market mood (calm or volatile)
description: "The calm / volatile label on the home page: rule, thresholds, how well it held up, and what it is not"
tags: [evaluation, market, ui]
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-12-07T16:00:00Z }
---

# What shipped (user asked for it, 2026-12-07)

A badge under the "Trade ideas" title: **Market mood: Calm / Volatile**, with the 20-day swing in % a year, the usual level, source and date. It describes how choppy the S&P 500 is. It never says up or down, and it changes no score or ranking.

- Backend `app/market_regime.py`: `GET /api/market-regime` (no login, like `/api/data-status`), SPY daily closes from Yahoo Finance (unofficial), cached 6 hours, 502 when Yahoo fails (the UI then hides the badge) · tests `tests/test_market_regime.py` (7)
- Frontend `components/ideas/MarketMood.tsx`, data helper `getMarketRegime` in `lib/recommendations.ts`

# Rule

20-day volatility of SPY, annualised. Turns "volatile" above **20.9%**, back to "calm" only below **16.8%** (so it does not flicker). Both are percentiles (75th, 60th) of 1999-2014; usual level 15.1% is the median.

# How it held up (offline, SPY 1999-2026, scripts not kept in the repo)

| Check | Result |
|---|---|
| Next 20 days, volatile vs calm label, 2020-2026 | swings 1.7 to 1.8x harder after "volatile" (25.0% vs 14.2%) |
| Flips per year | 2.3 to 4.4; the label lasts 2 to 4 months |
| Inside single years | only 1.1 to 1.4x in most years (2025: 2.0x, 2026: 0.8x), so it mostly separates calm years from rough years |
| Simple volatility rule vs a 2-state HMM | the rule is as good or better and is easier to explain, so the app uses the rule |

The locked rule "at least 1.5x in every year with both labels" was **not met**; the label is a rough guide, and the UI says so.

# Not used

- Bull / bear label: an SMA200 rule matched a 20%-fall definition on 87% of days (caught the 2020 and 2022 bears, 8 and 18 days late; 11% false "down" days); an HMM did worse. Not in the app. On 2026-12-04 SPY was below its 200-day average but only 6.5% below its 1-year high.
- Switching trading on or off with the label: an HMM version cut the 2020-2026 max drawdown of SPY from 34% to 13%, but Sharpe was the same once the 2020 crash is removed and returns fell in rising years. Not built.
