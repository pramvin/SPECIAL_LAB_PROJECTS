---
type: Progress
title: Stage and task status
description: Status of the 8 pipeline stages and the tasks still open
tags: [status]
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-12-09T05:00:00Z }
---

Status: ✅ Done · 🟡 Built, unvalidated · ⬜ Todo · ⏸ Deferred (user brings it back) · ❌ Dropped

| # | Stage | Status | Files |
|---|---|---|---|
| 0 | Prices | ✅ | `pipeline/ingest.py` |
| 1 | Earnings trigger | ⏸ | |
| 2 | Yahoo Finance news (was Google News) | ✅ | `pipeline/news.py` |
| 2 | StockTwits (works), Reddit (blocked without keys); SEC and Yahoo fundamentals dropped from the AI step 2026-11-24 | 🟡 | [AI agent review](/architecture/agent-review.md) |
| 2 | X/influencer | ❌ | |
| 3 | Source check | ⬜ | |
| 4 | News sentiment (local ML) | 🟡 trained, labels unvalidated | `pipeline/sentiment.py`, `models/news_sentiment_model.joblib` · [News sentiment](/architecture/news-sentiment.md) |
| 5 | LLM analysis | 🟡 old single call · 🟡 click analysis (3 analysts, on click) built, local only | `pipeline/llm.py` · `Backend/agents/` ([AI agent review](/architecture/agent-review.md)) |
| 6 | Risk/size (ATR) | ✅ | `pipeline/rank.py`, `app/main.py` |
| 7 | Idea cards UI | ✅ (`ReasonText` link bug) | `frontend/src/components/ideas/` |
| 8 | Backtest/event study | ⬜ | |

# Open tasks

| ID | Task | Status |
|---|---|---|
| T0 | User labels `Backend/experiments/to_label.csv` (200 rows) | ⬜ waiting on user |
| T1 | Evaluate the sentiment labels (and the LLM) against the user's labels | ⬜ after T0 |
| T2 | Stage 3 source tier + corroboration | ⬜ |
| T4 | SEC EDGAR | ❌ dropped with the old agent team (2026-11-24) |
| T5 | LLM: rerun after `rank`, feed filtered news, check against labels | 🟡 |
| T6 | UI: credibility badge, fix `ReasonText` (uses the ML labels + News mood bar) | 🟡 |
| T7 | Earnings trigger: the calendar and surprise data are now collected (T19), no trigger or filter uses them yet | 🟡 |
| T8 | Backtest, event study, latency (state survivorship bias) · the S&P 500 join/leave log exists but only 40% of stocks removed since 2016 still have Yahoo prices (T19) | ⬜ |
| T11 | Numeric confirmation layer | ⬜ waiting on user approval · [Verification layer](/project/verification-layer.md) |
| T12 | Per-stock sentiment questionnaire | 🟡 backend ready, no UI |
| T14 | Click analysis: 3 analysts run when a stock is opened (1w), stored in `stock_analysis`; home page ML-only and 1 week only; old 12-agent review, quick review and hourly review job deleted; backup LLM (qwen then xAI), news gauge = positive minus negative · local only (2026-11-24): backend suite 318 tests and frontend build pass, real runs ok on a scratch DB · next: user tests with real prices, push, run on Neon | 🟡 · [AI agent review](/architecture/agent-review.md) |
| T13 | Personalized matching (branch `fais-questionire`): step 1 store all filtered stocks + `atr_pct` ✅ · step 2 matcher `app/matching.py` + `tests/test_matching.py` ✅ · step 3 API `/api/recommendations` ranks all stocks per user + UI shows match reasons ✅ · onboarding now 11 GICS sectors ✅ · real data needs `ingest` + `rank` ⬜ | 🟡 |
| T14 | Big-move badge (chart-only model, 1w): train ✅ · serve in `rank.py` + API + UI badge ✅ · needs real `ingest` + `rank` to show numbers ⬜ | 🟡 |
| T15 | Direction (up/down) prediction from news, chart, RSI/MACD, ML | ❌ dropped 2026-11-06 · [Direction prediction](/experiments/direction-prediction.md) |
| T16 | News sentiment: local ML model trained (2026-11-06), `pipeline.sentiment` run on 530 headlines, card UI shows labels + News mood bar ✅ · headlines exist for only 12 tickers, so run `pipeline.news` for the current ideas ⬜ · labels unvalidated vs humans ⬜ | 🟡 |
| T18 | Hourly news routine: archive, score, price reaction after each headline, local LaunchAgent (built 2026-11-21, ran on Neon; the AI filter and quick-review steps were removed 2026-11-24) | 🟡 · [Hourly news routine](/architecture/news-routine.md) |
| T19 | Market context data and shadow Top 5 portfolios: built with scratch-DB tests; intraday live-session validation and portfolio results remain pending. Weekday ingest + rank workflow is implemented locally at 23:30 UTC, with manual dispatch, a required PostgreSQL secret and serialized runs; publication and a GitHub run remain pending. | 🟡 · [Market context data](/architecture/market-context-data.md) · [Shadow Top 5 portfolios](/architecture/shadow-portfolios.md) · [Daily refresh](/runbooks/daily-refresh.md) |
| T21 | Market mood badge (calm / volatile, from SPY 20-day volatility) on the home page: backend `app/market_regime.py` + 7 tests, `MarketMood.tsx` · seen working in the browser on real Yahoo data (2026-12-07: Volatile, 28% vs usual 15%), frontend build passes · in the pull request from `feat/risk-tools` | 🟡 · [Market mood](/experiments/market-regime.md) |
| T22 | Big-move chance: an echo state network improves which stock gets which of the old model's percentages (+0.021 AUC on 2025-2026; the over-stated top numbers are fixed) · tests pass, local DB re-ranked and served by the API (2026-12-07) · in the pull request from `feat/risk-tools` · Neon re-rank ⬜ | 🟡 · [Chart features](/experiments/chart-features.md) |
| T23 | Usual swing box (5 trading days, each side crossed about 2 weeks in 10) on the 1-week stock page: `app/swing_range.py` + 4 tests, `SwingRange.tsx` · seen working in the browser on the local DB, frontend build passes (2026-12-07) · in the pull request from `feat/risk-tools` | 🟡 · [Trading pipeline](/experiments/trading-pipeline.md) |
| T17 | Wallet + trading DB: `wallet.py` / `trading.py`, startup schema, endpoints, tests, docs | 🟡 due Friday |
| T20 | GEPA self-improving chart analyst (offline): big moves only match the big-move tool, direction and the buy-signal filter are coin flips · code deleted 2026-12-09 ([results](/experiments/gepa.md)) | ❌ Dropped |
| T24 | Buy-signal research pipeline (offline): all 9 methods failed and the diagnostics found no model better than equal weight · code and data moved out of the repo 2026-12-09 | ❌ Dropped · [Buy-signal pipeline](/experiments/buy-signal-pipeline.md) |

Experiment results: [Results](/experiments/results.md)

Backend security: SHA-256 session storage and repeatable legacy migration are implemented locally on `feature/Security`; see [Auth and security](/architecture/auth-security.md). Stage 4 dependency review is resolved: `httpx2` and `PyYAML` are declared; all 327 tests pass in a clean requirements-only Python 3.14.5 environment using `httpx2` 2.18.0, with no legacy `httpx` installed. `pip check` passes. No commit or push.
