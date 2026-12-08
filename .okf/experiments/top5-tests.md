---
type: Experiment Results
title: Top 5 tests (sizing, holding length, tuning)
description: "The app's Top 5 against SPY and random picks, longer holding, and a tuned momentum recipe that beats SPY on 2024-2026 but not on 2006-2021"
tags: [evaluation, top5]
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-12-08T08:33:29Z }
---

Exploratory, 2026-12-07. Today's S&P 500 members only. The test scripts were removed from the repo (user, 2026-12-08).

# The app's own 1-week rules (60 weeks, 2025-09 to 2026-12, $1,000, 500 stocks)

- Bought at the same close, 5 start days: default list $1,157, $1,034 after 0.1% fees; random $1,201 and SPY $1,126 without fees. Sizing by swing or by market mood changed little
- Bought at the **next** close, after fees: $1,126 at 1 week (SPY $1,129). A one-day shift moves the result about $90, so small gaps mean nothing
- Holding 13 to 26 weeks: median $1,204 to $1,284, but start days range from $723 to $2,109 (only 2 to 5 buys)

# Tuning (closes only, 311 stocks, next close, after fees)

96 recipes (8 scores, trend filter on or off, hold 1 to 26 weeks), best chosen on 2022-06 to 2023-12, then tested on 2024-01 to 2026-12. A stock is buyable **only after it joined the index** (`index_changes`, local DB). Without that rule the winner showed +85% a year, which was bias: do not quote it.

- Chosen: top 5 by 12-month return, no filter, hold 8 weeks. **+33% a year vs SPY +18%**, above 97% of random runs (passes the locked rule). $1,000 to $2,287 (SPY $1,606, random $1,502); 38 of 40 start days beat SPY
- **Weak:** MRNA, PLTR and HWM give 79% of the gain (without them +6% a year); 2026 it lags SPY (-4% vs +7%); worst fall -36% vs -19%
- Still biased: stocks dropped from the index are missing, and only 311 of 500 have long prices. The test years were looked at twice
- Longer holding helps the typical recipe: median +6% (1 week) to +16% (26 weeks) a year
- **Failed on 2006-2021** (checked 2026-12-08): $3,902 vs SPY $5,069 and a random median of $6,148; see [Trading pipeline](/experiments/trading-pipeline.md)
- Not in the app. The user parked it (2026-12-07) and asked for a forward record

# Forward record (written before the prices exist, do not edit the picks)

The score is the return from 252 to 21 trading days ago (latest month skipped), equal money, all current members.

| Written | Picks (prices to 2026-12-03) | Rule for scoring | Result |
|---|---|---|---|
| 2026-12-07 | MRNA, SNDK, MU, DELL, HPE | buy at the 2026-12-07 close, sell 40 trading days later (about 2027-02-04), 0.1% per side, against SPY over the same days | open |

At the sell date: fill the result and write the next picks. Nothing runs automatically. One 8-week round proves nothing; it takes many.
