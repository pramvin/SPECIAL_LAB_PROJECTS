# Update Log

## 2026-12-09
* **Removal**: the code of the failed experiments was deleted at the user's request: the GEPA experiment with its tests, plan and Kaggle notebook, the direction and long-short scripts, and the offline buy-signal pipeline (its code, tests and data now sit outside git). The results stay in the experiment concepts; the code is in git history.

## 2026-12-08
* **Removal**: the margin concept and the pipeline test scripts were deleted at the user's request; the combined-search results were taken out of the trading pipeline concept.

## 2026-12-07
* **Superseded in part**: the 2026-12-06 "no Kaggle" decision now has one exception, the GEPA learning run on a Kaggle notebook (user: the MacBook would overheat) — [Brief](/project/brief.md). The Kaggle runbook and gateway stay deleted.

## 2026-12-06
* **Retired**: Kaggle is no longer used (user decision): the Kaggle runbook, the Kaggle gateway notebook and its server are deleted, and the GEPA experiment runs on a local Ollama on the user's MacBook — [Brief](/project/brief.md). Older entries below still name Kaggle and Laya because this log is append-only.

## 2026-11-30
* **Retired**: the Laya, FinBERT and early LLM experiment sections (old A to G) are removed from [Results](/experiments/results.md); only the probability model and the big-move retrain remain, now sections A and B. Leftover Laya notes are removed from the progress table, the Kaggle runbook and the index. Qwen is the only LLM in use.

## 2026-11-24
* **Replaced**: the 12-agent review, the quick review, the hourly review job and the AI news filter are superseded by the click analysis (three analysts, run when a stock is opened, stored in `stock_analysis`); the home page no longer shows any AI output — [AI agent review](/architecture/agent-review.md).
* **Retired**: the SEC, fundamentals and macro data in the AI step, the bull/bear, trader, risk and portfolio-manager roles, and the Buy/Overweight/Hold/Underweight/Sell ratings.
* **Replaced**: the single `AGENT_LLM_*` model is superseded by a main model plus a backup (`AGENT_LLM_FALLBACK_*`): qwen first, xAI `grok-4.3` on error or 50 s of silence — [AI agent review](/architecture/agent-review.md).

## 2026-11-22
* **Replaced**: the agent review prompts and data. The short prompts and the FMP fundamentals source are superseded by the full TradingAgents instructions and Yahoo Finance fundamentals, indicators and macro; the old tab layout of the AI panel is superseded by the verdict card with a More info area — [AI agent review](/architecture/agent-review.md).
* **Retired**: unused frontend dashboard, sidebar and mobile top bar components with their mock data, the FMP fetchers, and `triage.is_triage`; all repository files are now in English.

## 2026-11-21
* **Replaced**: the agent review's LLM is back on `gateway.9arm.co` (qwen3.8-27b-fp8) by user choice, superseding xAI `grok-4.3`; the gateway answered without a visible 503 but a full review takes ~16 min — [AI agent review](/architecture/agent-review.md).

## 2026-11-18
* **Replaced**: the agent review's LLM `gateway.9arm.co` (qwen3.8-27b-fp8) is superseded by xAI `grok-4.3`; the gateway was too slow and could not disable thinking — [AI agent review](/architecture/agent-review.md).

## 2026-11-06
* **Retired**: Laya (the Kaggle event/filler/sentiment model) and its filler step are removed from code and UI; the local ML headline label replaces it — [News sentiment](/architecture/news-sentiment.md). The Kaggle runbook now covers the LLM only — [Kaggle gateways](/runbooks/kaggle-gateways.md).
* **Retired**: up/down prediction as a product claim, after every test failed — [Direction prediction](/experiments/direction-prediction.md).

## 2026-11-01
* **Creation**: Created this knowledge bundle in OKF v0.2 format in place of the old `memory-bank/` (older history lives in git) — [Index](/index.md).
* **Deprecation**: `memory-bank/` and the old read/write rules in `CLAUDE.md` are replaced by `.okf/` and the `okf` skill in `.claude/skills/` — [Project brief](/project/brief.md).
