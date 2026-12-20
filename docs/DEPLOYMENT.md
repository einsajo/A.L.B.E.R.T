# Deploying the A.L.B.E.R.T. MVP (free tier, demo)

Read `PRIVACY_FIRST_MVP_AND_FREE_HOSTING_PLAN.md` first. The hosted demo is for
**synthetic / non-sensitive data only** until the full privacy/security review
is done. Do not upload private documents, real personal data, or credentials.

## What this deployment gives you

- HTTPS by default (Render terminates TLS).
- Owner passphrase login (session cookie, HttpOnly, SameSite=Strict, Secure on HTTPS).
- Rate limits, login lockout, same-origin checks, security headers.
- Monthly external token budget + kill switch.
- Export/import/delete controls for your data.

## Environment variables

| Variable | Required | Purpose |
|---|---|---|
| `ALBERT_PASSPHRASE` | yes (public) | Owner login passphrase. Without it the app runs open — never do that publicly. |
| `OPENAI_API_KEY` | for external AI | Server-side only. Never in the frontend. |
| `OPENAI_MODEL` | no | Defaults to `gpt-4.1-mini`. |
| `ALBERT_DB_PATH` | no | SQLite path, default `./data/albert.db`. |
| `ALBERT_MONTHLY_TOKEN_CAP` | recommended | Hard monthly token budget, e.g. `2000000`. External AI pauses when reached. |
| `ALBERT_EXTERNAL_DISABLED` | no | `1` = owner kill switch for all external AI. |
| `ALBERT_MEMORY_IN_CHAT` | no | `off` disables relevant-memory injection. |
| `ALBERT_RATE_CHAT_PER_MIN` / `ALBERT_RATE_VOICE_PER_MIN` / `ALBERT_RATE_LOGIN_PER_MIN` | no | Rate limit overrides (defaults 30/10/10). |

## Render free web service (Docker)

1. Push the repo to GitHub (already done).
2. Render dashboard → New → Web Service → connect the repo.
3. Runtime: Docker (the included `render.yaml` and `Dockerfile` are detected).
4. Plan: **Free**. Health check path: `/api/health`.
5. Add `ALBERT_PASSPHRASE` and `OPENAI_API_KEY` in the dashboard's secret env vars.
6. Deploy. First cold start after idle can take ~a minute — that is normal on the free tier.

### Hard truth about free-tier storage

Render's free filesystem is **ephemeral**: SQLite data is lost on restart,
redeploy, and spin-down. For the evaluation MVP this is acceptable:

- Use synthetic/fictional data, as the privacy plan requires anyway.
- Export before any redeploy: `GET /api/export` (signed in) downloads all
  conversations, memories, and knowledge as JSON.
- After a fresh deploy: `POST /api/import` with that JSON restores everything.
- Durable Postgres hosting is a later milestone (needs a verified migration).

## Verify after deploy

1. Open the URL — you must get the sign-in screen, not the app.
2. Wrong passphrase → rejected; 5 wrong attempts → 10-minute lockout.
3. Sign in → chat a local question (`LED on 12V`) → works with zero API cost.
4. Ask something needing the external model → approve → reply arrives; the
   sidebar shows this month's token usage against the cap.
5. `GET /api/health` shows `auth: enabled` and your budget cap.
6. Set `ALBERT_EXTERNAL_DISABLED=1` temporarily → external chat must refuse
   politely while local tools keep working.

## If free hosting is too unreliable

Run the same app on a machine you own (`uvicorn backend.app:app --host
127.0.0.1 --port 8000`) and reach it only on your trusted network. That is the
no-cost, highest-privacy mode, and the future home-server/Pi path.
