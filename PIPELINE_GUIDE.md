# PlanWise AI

A personalized short-term stock idea web app for the **S&P 500**. It pulls daily prices and recent news, ranks stocks
with a transparent scoring rule, and uses AI to read the news and explain each idea in plain language.

> **Not investment advice.** Scores and weights are unvalidated guesses and have not been backtested.
> No payments, no real trading, no bank connections.

## Scope (locked decisions)

- S&P 500 only, **long only**, holding periods `1w`, `1m`, `3m`
- The sentiment model runs locally. The old single-call LLM needs `LLM_URL` / `LLM_TOKEN`; the GEPA experiment runs `qwen3:8b` through local Ollama
- No X/Twitter or influencer data. News comes from Yahoo Finance (yfinance)
- The AI only **explains**. It never changes the score, entry, stop or target
- Web UI is in English

## How it works

```
S&P 500 list + prices (yfinance)  ->  rank (score, entry, stop, target)  -> recommendations
Yahoo Finance news                 ->  news_items
news_items  -> local ML model     ->  news_scores   (good/bad/neutral)
news_items  -> LLM (qwen3:8b)     ->  llm_analysis  (up/down/unclear, reasons, cited headlines)
FastAPI  <-  SQLite (planwise.db)  ->  Next.js idea cards
```

| Step | Command (run from `Backend/`) | What it does |
|---|---|---|
| Prices | `python -m pipeline.ingest` | S&P 500 universe and daily prices, validated rows only |
| Rank | `python -m pipeline.rank` | Scores stocks, sets ATR stop and target. **Replaces all recommendations** |
| News | `python -m pipeline.news` | Yahoo Finance headlines (only recent ones kept, so run regularly) |
| Sentiment | `python -m pipeline.sentiment` | Tags each headline good / bad / neutral with a local model |
| LLM | `python -m pipeline.llm` | Per stock: direction, confidence, reasons, cited headlines |

The AI models:

- **Local sentiment model** (tf-idf + LinearSVC): tags headlines. Display only
- **qwen3:8b** via Ollama: reads up to 15 headlines per stock and answers in a fixed JSON schema (validated in code)

## Repo layout

```
Backend/    FastAPI app, SQLite DB, pipeline steps, experiments
frontend/   Next.js web app
.okf/       project knowledge in OKF format (start at .okf/index.md)
OVERVIEW.md, PIPELINE_SPEC.md   original project docs
```

## Run the backend

Requires Python 3. From the repo root:

```bash
cd Backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --port 8000
```

- API docs: http://127.0.0.1:8000/docs
- Restart the server after editing backend code
- The SQLite file `Backend/planwise.db` is git-ignored. If `recommendations` is empty, `app/seed.py` inserts 12 sample ideas

## Run the frontend

Requires Node.js and npm. In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000 (Next.js uses 3001 if 3000 is busy). The frontend proxies `/api/*` to the backend at
`http://127.0.0.1:8000`. To point it elsewhere, set `BACKEND_URL` **before** `npm run dev` or `npm run build`
(the value is baked in at build time).

## Refresh the data

Run from `Backend/`, in this order:

```bash
.venv/bin/python -m pipeline.ingest     # prices, about 90 s
.venv/bin/python -m pipeline.rank       # rebuilds recommendations
.venv/bin/python -m pipeline.news       # add --all for all 503 stocks, about 9 min
.venv/bin/python -m pipeline.sentiment # local sentiment model
.venv/bin/python -m pipeline.llm        # LLM, needs LLM_URL and LLM_TOKEN in Backend/.env
```

Always run `news`, `sentiment` and `llm` **after** `rank`, because `rank` rebuilds the recommendations.
Yahoo Finance only returns recent headlines, so the news archive only grows if `news` is run regularly.

## Experiments

`Backend/pipeline/llm_ab.py` compares how the LLM's answers change when one thing changes (same prompt, temperature 0).
Run from `Backend/` with `LLM_URL` and `LLM_TOKEN` set:

```bash
.venv/bin/python -m pipeline.llm_ab --arm anon     # hide company name and ticker
```

First results on 42 stocks: hiding names barely changes the output, and the LLM still says "up"
for about 80% of stocks. There are no human-labeled answers yet, so these results cannot say which version is right.
Details: `.okf/experiments/results.md`.

## Status

Done: prices, news, ranking with ATR stop and target, idea cards UI, first LLM runs, local sentiment model.
Not done: source credibility check, event/rumor/filler tagging, hand-labeled evaluation, backtest.
See `.okf/project/progress.md` for the full list.
