---
type: Experiment Results
title: Research data integrity and survivorship bias
description: "Yahoo has no delisted stocks; the pipeline adds the free WIKI archive for 2015 to March 2018, test years still lack them"
tags: [data, audit]
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-12-09T00:30:00Z }
---

Reports are in the archive `~/Desktop/planwise-research-archive/research/reports/` (outside git, see [Buy-signal pipeline](/experiments/buy-signal-pipeline.md)): `data_integrity/`, `vendor_validation/` (adapter design, WIKI validation, acceptance template, missing registry).

# Yahoo

| Question | Answer |
|---|---|
| Member list since 2015 | 745 ticker histories · 99.96% same as a second list (both use Wikipedia from 2019) |
| Price coverage | 90.3% of member days · 78% in 2015, 99% in 2026 |
| Delisted companies | no usable history · at least 96 are gone · no delisting returns |
| Bias | equal weight beat the fund RSP by 0.8 points a year, rough; likely larger for stock picking |

# Provider layer (user: do not wait for Sharadar, buy nothing)

- One schema, one adapter per source, one acceptance test. Never mix two sources in one security
- Run on real data: yahoo, wiki, eodhd (demo AAPL only). Never run: norgate, crsp
- Missing registry: 146 tickers, 149 stretches · confidence high 83, medium 27, unresolved 39 (not guessed)

# WIKI archive, 2015-01-01 to 2018-03-27

**Used in the offline pipeline** (user, 2026-12-08; licence of the mirror is "Unknown", so not for publishing).

- 133 companies Yahoo has nothing for, as separate `~wiki` series, never joined to Yahoo prices
- Member days with a price: 81.8% → 99.6% in the window, 90.3% → 95.1% overall · 50,524 training rows added
- No label past a file that just stops; sold at last close only if trading really ended
- No second source for these companies · no delisting returns · spin-offs unadjusted (TGNA repaired)
- Comparison rerun with it: still 0 of 9, [Buy-signal pipeline](/experiments/buy-signal-pipeline.md)

Found on the way: Yahoo's DD before Sept 2017 is Dow Chemical's history, not du Pont's (DOW therefore not added).

# Ready for full-scale experiments?

**No.** The fill changes training years only. Walk-forward tests start in 2019, where delisted stocks are still missing.

- Sharadar (Prices, 299 USD a year) lists 138 of the 146 tickers; licence may not allow a student project: `data_integrity/sharadar_check.md` has an email draft. No CRSP access
