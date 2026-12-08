---
type: Experiment Results
title: Trading pipeline (steps 3, 5, 6, 7)
description: "Community 7-step pipeline tests: no buy signal or bet size passes on 2006-2021, only the swing range is in the app"
tags: [evaluation]
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-12-08T10:07:51Z }
---

# Step 3: buy signal (failed, nothing added to the app)

Checked 2026-12-08 on 2005-2021 closes never used before (user approved the Yahoo download): 311 current members, buyable only after joining, next close, 0.1% per side. Pass rules written before the runs. Missing delisted stocks flatter every result against SPY, and they still lose.

| 2006-2021, $1,000 | End | Worst fall |
|---|---|---|
| Hold SPY | $5,069 | -55% |
| Top 5 12-month winners, 40 days | $3,902 | -63% |
| Same with market switch | $2,052 | -36% |
| Top 10% winners with switch | $2,717 | -29% |
| The parked "$2,876" recipe (long and short, network filter) | $2,205 | -39% |

- **The $2,876 result (vs SPY $1,996, 2023-2026) does not hold:** on the older years it equals random picks ($2,227), and in its own years 2023-2026 it falls from a $2,697 median over 20 rebalance days to $1,527 (SPY $1,996) once stocks are buyable only after joining the index. Do not quote it
- Full write-up in Thai for the user's friend: `STEP3_SIGNAL.md` (repo root)
- Recipe: every 20 days the top/bottom 10% by 12-month return (latest month skipped), only the top 30% big-move score; volatile = cash, calm above the 200-day average = long winners, calm below = short losers
- Second round: 18 textbook long-only signals, chosen on 2006-2013 (calmest 5 stocks), failed on 2014-2021 and 2022-2026 against SPY and random. Another (calmest 10%, 3-month swing) edged SPY per risk in all three periods, by only 0.01 in the later two; picked only in hindsight, not counted
- Earlier on 2022-2026 only: ten textbook buy rules and seven buy-and-short rules all failed
- The test scripts were removed from the repo (user, 2026-12-08)

# Step 5: confidence and bet size (failed, nothing added to the app)

Pass rules locked before the runs.

- **Bet size:** 5 random stocks held a week, 311 stocks, 2022 to 2026-11, no fees. Needed: worst 5% weeks at least 10% smaller than equal money with no lower return per risk, in both 2022-2023 and 2024-2026. Money by 1 / swing: bad weeks only 5 to 6% smaller. Half invested when the market is volatile: 25% smaller in 2022-2023 but return per risk fell (0.038 to 0.027)
- **Confidence:** 2026, the top fifth by big-move chance. When the two models agree, big moves are more frequent (49% vs 39%) but the shown number already says so (54% vs 40%), so agreement adds nothing: no confidence label
- Sizing by "chance to win" (Kelly) needs a direction signal, which does not exist here
- **Tuned 2026-12-08** (17 methods, chosen on 2006-2013, picks = momentum top 5 and random 5): the winner targets 10% yearly swing. Later it cut the worst fall (2014-2021: -39% to -19% random picks) but earned less ($2,895 to $1,786) and return per risk was lower in 2014-2021 and 2022-2026. Money by 1 / swing changed almost nothing. It trades money for calm; it is not an improvement
- Same sizing on the app's own Top 5: [Top 5 tests](/experiments/top5-tests.md)

# Step 6: weekly swing range (passed, in the local app)

Aim: a line that normal swings touch only 2 weeks in 10 (checked within the next 5 days).

- **Passes:** multiplier x (20-day daily volatility x sqrt 5), where the multiplier is the 80th percentile over the **last 26 weeks**, separately for 5 volatility groups. Touched 20 to 21% on 2026 (500 stocks, day highs/lows; calm to wild groups 18 to 23%) and 20% on 2022-2025 (311 stocks, closes only). Typical distance 4% (calm) to 9% (wild)
- Failed: same % for all, a multiplier fixed on 2025, quantile regression with or without the network (all touched 23 to 28% in the rougher 2026)
- The rolling version was designed after seeing the first failure; 2022-2025 is its independent check
- It is a **range, not a profit target**: both sides are about equally far. The old card stop/target (guessed ATR multipliers) stays removed
- In the app: `app/swing_range.py` (`GET /api/swing-range/{ticker}`, login, from the stored daily prices, cached 1 hour) and `SwingRange.tsx` on the 1-week stock page
- It reacts late: after one huge day the range stays wide for 20 days (NVDA showed -22% / +22% on prices to 2026-12-03 after a +31% day on 2026-11-23)

Pipeline steps: 1 market mood and 2 network are in the local app; 3 failed; 4 dropped by the user; 5 failed; 6 swing range is in the local app; 7 failed. The user dropped steps 3, 5 and 7 (2026-12-08).

# Step 7: when to sell (failed, dropped)

A small agent (policy iteration on boosted trees, no LLM) says hold or sell daily; learned on 2022-06 to 2023-12, tested 2024-01 to 2026-12 on the [parked recipe](/experiments/top5-tests.md), full 40-day rounds only, fees in. Locked rule: not less money than holding, worst fall 5 points smaller, above 95% of random selling.

- Holding: $1,000 to $1,935, worst fall -37%
- First agents: money reward $1,529, -32%; falls counted double sold at once every time (a flaw of that reward)
- **Tuned walk-forward** (settings re-chosen each half year on the 126 days before it, same pass rule): agent $1,624, -35%, no better than random selling (above 40%), so the earlier 94% was not stable. A tuned trailing stop chose "never sell" in 5 of 6 half years ($1,923). More tuning on the same years would only find luck; new information (not price) is the only untried route
- Fixed trailing stop, parked picks (never sell $1,935, -37%): 5% $1,065, -19% · 10% $1,391, -22% · 20% $1,667, -30% · 30% $1,903, -35%. Random picks: 10% $1,242, -17% (never $1,365, -19%). It buys a smaller fall with less money; it does not add return. It was shown in Paper Trading for one day and removed (user, 2026-12-08)
- Rule "sell below the usual swing": $1,526, -21%. It cuts the fall but costs money; random picks showed the same pattern
