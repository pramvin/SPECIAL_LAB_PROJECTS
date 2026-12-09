---
type: Architecture
title: Auth and security
description: Login, password hashing, rate limit, password reset, and known limits (read from Backend/app/main.py)
tags: [architecture, security]
generated: { by: codex/gpt-6, at: 2026-12-04T12:44:25Z }
sources:
  - id: guide
    resource: AUTH_SECURITY_GUIDE.md
    title: Han's auth guide
    author: human:han
---

Author's full guide (Han): `AUTH_SECURITY_GUIDE.md`[^guide]

# What exists

- Passwords are **hashed with scrypt** + a random per-user salt (not encrypted) · 8–128 characters
- More than 5 failed logins in 15 minutes → 429 (per email + IP) · the error message is identical in every case
- Forgot password: random token stored as a SHA-256 hash, single use, expires in 30 minutes, request count is limited · without SMTP the link is printed to the terminal (production requires `SMTP_HOST`)
- `session` cookie: `httponly`, `samesite=lax`, `secure` only when `APP_ENV=production` · lives 7 days
- Auth events (login/logout/failures) are logged, never passwords or tokens

- Session cookies contain random bearer tokens; the database stores only SHA-256 digests in `sessions.token_hash`. Authentication and logout hash the cookie before lookup. A stored digest cannot be used as a cookie.
- Startup migrates legacy `sessions.token` rows atomically on SQLite and PostgreSQL through dbcompat, preserving users and expiry times. The column rename marks completion, so restarts do not hash twice. Failure rolls back schema and data; retry is safe. Stop all old backend workers before deploying because they require the old column. Existing cookies remain valid.
- Auth/session regression tests cover login, registration, logout, expiry, rate limits, password-reset revocation, migration rollback/restart, and the PostgreSQL adapter contract; no live PostgreSQL verification was performed.

# Known limits

- The rate limit uses the caller's IP: behind the Next proxy everyone may look like one IP (not tested)
- No HTTPS in the code (set up at deploy time) · no 2FA · other DB data is not encrypted

[^guide]: AUTH_SECURITY_GUIDE.md
