---
type: Tech Context
title: Tech stack and cautions
description: Stack, ports, and tooling cautions (commands live in runbooks)
tags: [tech]
generated: { by: claude-code/claude-sonnet-5-5, at: 2026-12-07T12:45:00Z }
---

- **Frontend:** Next.js **v16** (breaking changes: read `frontend/node_modules/next/dist/docs/` before writing code) + React + TS · port 3000 (use `-p 3001` if it clashes with another project)
- **Backend:** Python 3.14, FastAPI, uvicorn, yfinance, pandas, lxml, requests · port 8000 · SQLite `Backend/planwise.db` (git-ignored) locally, Postgres (Neon) when `DATABASE_URL` is set · `Backend/app/dbcompat.py` picks the engine (`PLANWISE_DB` always forces SQLite) · write SQL in the portable subset (`?`, `ON CONFLICT`, `RETURNING id`)
- **AI:** click-analysis LLM = remote OpenAI-compatible API (`AGENT_LLM_*` in `.env`, [AI agent review](/architecture/agent-review.md)) · the older stage-5 `pipeline/llm.py` still expects an Ollama-style gateway at `LLM_URL` (nothing in the repo serves it any more) · the GEPA experiment calls a local Ollama (`qwen3:8b`) on the user's MacBook ([GEPA experiment](/experiments/gepa.md)) · news sentiment and the big-move model are scikit-learn files that run locally ([News sentiment](/architecture/news-sentiment.md))
- Data: [Data sources](/architecture/data-sources.md) · commands: [Daily refresh](/runbooks/daily-refresh.md)

# Cautions

- **Never install torch/transformers** · a local LLM runs only through Ollama on the user's MacBook, and installing or downloading it needs the user's yes first (scikit-learn joblib models are fine)
- `Backend/.env` is secret: never print its contents · **never guess a token character by character** (blocked as credential guessing)
- `npm run dev` uses `next dev --webpack` (Next 16.3.8 rejects `--turbopack=false`)
- Render free disk is wiped on sleep/redeploy, so the deployed backend needs `DATABASE_URL` (Neon) · Postgres path verified on 2026-11-17 against `postgres:17` in Docker and against Neon (register, login, reset password, logout) · not yet checked on Render itself · fill Neon with `DATABASE_URL=… python -m pipeline.migrate_to_postgres` (copies market tables from the local `planwise.db`, leaves users alone, safe to re-run) · `.env` has an unquoted `&` in `DATABASE_URL`, so do not `source` it: use `export DATABASE_URL="$(grep '^DATABASE_URL=' .env | cut -d= -f2-)"`
- Test against a copy of the DB (`PLANWISE_DB=/path/copy.db`) on a temporary port · the backend has no `--reload` · macOS has no `timeout`
- Run `tsc --noEmit` / `npm run lint` / `npm run build` before saying frontend work is done
