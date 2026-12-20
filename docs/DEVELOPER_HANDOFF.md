# A.L.B.E.R.T. — Developer handoff guide

**Audience:** The developer implementing the MVP with the repository owner  
**Repository:** https://github.com/einsajo/A.L.B.E.R.T  
**Baseline reviewed:** 2026-12-20  
**Status:** Working foundation; not production-ready

Read this document and `PROJECT_SPECIFICATION.md` before changing code. Also read `PRIVACY_FIRST_MVP_AND_FREE_HOSTING_PLAN.md`. This guide explains the product, current code, local setup, workflow and implementation order.

## 1. Understand the product before coding

A.L.B.E.R.T. is a personal assistant and engineering companion. It is not a generic chatbot skin, not a SignCall/Twilio product, and not an attempt to train a foundation model from scratch.

The long-term product should:
- Understand English, Malayalam, Manglish and mixed-language conversation.
- Have a stable, model-independent identity/personality: approachable companion with a composed J.A.R.V.I.S.-inspired style; never impersonate Albert Einstein.
- Keep user-owned identity, memory, project knowledge and settings independent of the AI provider.
- Prefer local tools and local models where practical; use external AI only for tasks that need it and are approved.
- Work in a useful reduced mode without internet or API credits.
- Become portable to Raspberry Pi 5 (16 GB, ARM64, CPU-only), but do not make Pi hardware a dependency for the current web MVP.
- Help particularly with electrical/electronics engineering, embedded systems, software and everyday tasks.

### The central privacy principle

The user has stated this as the main purpose of A.L.B.E.R.T.:

> Personal details must not be sent to private AI providers without the user's approval. In most cases A.L.B.E.R.T. should intelligently substitute sensitive information automatically.

This is an architectural requirement, not a UI disclaimer:
- Keep personal information and the alias map local.
- Automatically replace detected sensitive values in outbound text with request-scoped placeholders.
- Send only the minimum necessary, protected context.
- Never silently send original sensitive values.
- Block and ask when detection is uncertain or redaction could distort meaning.
- Require informed, explicit approval to disclose the original, showing the actual content and destination.
- All external providers and tools must use the same mandatory Privacy Guardian. No feature may call an SDK directly with raw user content.
- Do not claim regex-based masking guarantees anonymity.

**MVP hosting compromise:** The owner has accepted that test data may be held by third-party free hosting providers. This does not mean the privacy principle is cancelled. Use fictional/synthetic data for the hosted prototype until authentication, storage controls and privacy/security review are complete. Do not commit real user data to GitHub.

## 2. Current codebase map

| Path | Responsibility |
|---|---|
| `backend/app.py` | FastAPI application, SQLite connection/schema, HTTP routes, provider construction |
| `backend/service.py` | Chat orchestration: local routing, external approval, privacy inspection, provider invocation and message persistence |
| `backend/privacy.py` | Current pattern-based outbound inspection and reversible request-scoped aliases |
| `backend/providers.py` | Provider interface, OpenAI adapter and deterministic mock provider |
| `backend/personality.py` | Stable system prompt and personality/language/engineering policies |
| `backend/router.py` | Local-first intent routing, local memory/knowledge search, diagnostics and help |
| `backend/engineering.py` | Deterministic electrical/electronics calculations |
| `frontend/index.html` | Chat and workspace structure |
| `frontend/app.js` | Browser UI, API calls, chat approval controls and workspace interactions |
| `frontend/style.css` | Responsive visual design |
| `tests/test_app.py` | FastAPI, service, local routing and privacy tests |
| `PROJECT_SPECIFICATION.md` | Product vision and long-term requirements |
| `README.md` | Quickstart and current feature summary |
| `requirements.txt` | Python dependencies |
| `.env.example` | Names of supported local environment variables; contains no secrets |

### Current request flow

1. Browser sends a message to `POST /api/chat`.
2. `backend/app.py` validates the request and calls `backend.service.run_chat`.
3. `backend.service` checks whether `backend.router.try_local` can answer it without a model.
4. If no local handler applies, the API currently requires per-request external approval.
5. `backend.privacy.inspect_outbound` replaces a limited set of detected patterns with placeholders and flags some high-risk phrases.
6. The service prepares a system prompt plus up to 12 recent messages and calls the configured provider.
7. The service restores aliases locally and stores the exchange in SQLite.
8. The browser displays the reply and whether execution was local or external.

Do not assume this existing flow is already a complete privacy solution. The current detector recognises only a small number of structured patterns and high-risk phrases; it does not reliably identify all names, addresses, Malayalam/Manglish identifiers, indirect identifiers, confidential project context or sensitive meaning. The current flow can send recent conversation context after approval and needs a stricter design.

## 3. Existing functionality

Implemented in the current codebase (verify tests and actual branch before relying on any feature):
- Browser-based responsive interface.
- FastAPI backend and local SQLite persistence for conversations/messages.
- User-managed memory CRUD and local FTS5 search.
- User-managed text knowledge library and local FTS5 search.
- Local-first deterministic engineering tools, including Ohm's law, voltage divider, LED resistor, resistor/capacitor networks, RC time constant and battery runtime.
- Server diagnostics/help response.
- OpenAI Responses API adapter, configurable model and API key environment variable.
- Model-independent personality prompt.
- Basic pattern-based text inspection/aliases and per-request external approval.
- Mock provider for tests.

Not implemented or not production-ready:
- User authentication, account/session isolation, authorisation and production security.
- Complete/robust Privacy Guardian, user-defined sensitive vocabulary, risk scoring, approval preview and safe audit.
- Reliable public hosted persistence; current database is SQLite on local disk.
- Production database migration and backups.
- Usage/cost dashboard and enforced application-level budget.
- Local LLM inference and offline natural-language conversation.
- Robust web research/source retrieval.
- File/PDF import and safe external document processing.
- Private/local speech recognition and polished voice UI.
- Pi deployment and hardware testing.
- Production observability, backup/restore and recovery procedures.

## 4. Run the existing app locally

Requirements: Python 3.10+ and Git.

### macOS/Linux
```bash
git clone https://github.com/einsajo/A.L.B.E.R.T.git
cd A.L.B.E.R.T
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env locally; keep OPENAI_API_KEY empty until needed.
uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000
```

### Windows PowerShell
```powershell
git clone https://github.com/einsajo/A.L.B.E.R.T.git
cd A.L.B.E.R.T
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env locally; keep OPENAI_API_KEY empty until needed.
python -m uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000.

### Run tests
```bash
python -m pytest -q
```

Do not say a change is complete until tests pass locally and the PR's GitHub Actions checks pass.

### Test from Android on the same trusted Wi-Fi
Run Uvicorn on the development computer with `--host 0.0.0.0`, find its private LAN IP, and open `http://LAN-IP:8000` on the phone. Allow the port only on a trusted private network. Current app has no authentication; never expose this development server to the public internet or port-forward it.

## 5. Configuration and secrets

Current environment variables:
- `OPENAI_API_KEY`: server-side secret; never put in frontend code, Git, README, issue, screenshot, chat or logs.
- `OPENAI_MODEL`: defaults to `gpt-4.1-mini` in current app.
- `ALBERT_DB_PATH`: defaults to `./data/albert.db`.
- `LOG_LEVEL`: defaults to `INFO`.

For local development, use the ignored `.env` file. For Render or another host, enter the variable in that service's private environment/secrets dashboard. Never ask the owner to paste a key into GitHub or a chat.

The owner has an OpenAI API promotional credit grant (reported as approximately USD 2,500, with a near-term expiry). Verify the actual amount and expiry in the API organisation's Billing → Credit grants page; do not assume the amount or expiry based on conversation notes. Promotional API credits belong to the API organisation and are separate from ChatGPT subscription billing.

### Collaborator access to OpenAI

Do **not** send the owner's personal API key to the developer. OpenAI recommends unique keys per user and project-based access for collaboration. The owner should:
1. Sign in to https://platform.openai.com/ and select the API organisation that owns the promotional credits.
2. Open Projects and create a dedicated project named `ALBERT-MVP-DEV` (or use an existing dedicated A.L.B.E.R.T. project).
3. Set a conservative project spend limit if the UI allows it; also set usage alerts and monitor usage.
4. Invite the developer to the OpenAI organisation/project using their own account and the least privilege role required. The developer can create their own project key if their role permits. Do not share the owner's personal key or account login.
5. Keep a separate project/key for production later. Revoke developer access and rotate application credentials when the collaboration ends.

If organisation membership is not appropriate, the owner can create a dedicated workload/service-account key for the deployed app and enter it directly into the hosting provider's secret manager. Do not send it in plaintext to the developer. If the developer must configure the host, prefer granting scoped host access and let the owner enter the secret privately.

Never enable automatic top-ups unless the owner deliberately chooses them. Promotional credits are not a guarantee that paid billing cannot occur if paid billing is enabled or other credits remain.

## 6. GitHub collaboration rules

The owner remains repository owner. Invite the developer as a repository collaborator with **Write** access (not owner/admin unless truly required).

Required workflow:
1. Pull latest `main` before starting.
2. Create one feature branch per coherent task, e.g. `feat/privacy-guardian-core`.
3. Make small commits with clear messages.
4. Add/update tests for every behaviour change.
5. Open a pull request against `main`, explaining behaviour, security implications, test results and any migration.
6. Wait for CI to pass and review the diff before merge.
7. Never force-push shared branches or commit secrets/data.
8. Do not merge PR #7 voice work without reviewing raw-audio privacy: cloud transcription sends the complete recording; text redaction does not protect raw audio.

Before sharing repo access, check repository visibility. If it is public, all source and documentation are public. Keep credentials and private user data out of it. A private repository reduces casual visibility but is not a secret manager.

## 7. Ordered implementation backlog

Work in this order; do not skip ahead to new flashy features.

### P0 — Stabilise and make the development handoff reproducible
- Confirm `main` and open PR status; do not assume old PR state.
- Run full test suite and fix flaky/broken baseline tests.
- Add clear API route and data model documentation.
- Add dependency pinning/lock strategy and CI test instructions.
- Verify `.gitignore`, secret scanning and no committed database or `.env`.

### P1 — Privacy Guardian v1 (first major code milestone)
- Define typed inspection/risk decision object and a central egress interface.
- Improve detection for emails, phone numbers, common tokens/credentials, user-specified private terms and supported identifier patterns.
- Use local alias mapping, scoped to one request, never persist it or log originals.
- Separate safe-to-redact content from high-risk/ambiguous content that must be blocked for user review.
- Build a preview that identifies destination, categories, redactions and exact disclosure requiring exceptional approval.
- Remove blanket approval for sending entire recent conversation history. Include only minimum context, each message independently inspected.
- Make every external provider/tool call require a Guardian-approved request object. No direct SDK calls from routers, endpoints or UI.
- Add tests with a spy/mock provider proving detected original values are never received; tests for fail-closed, alias restoration, no sensitive logging and no accidental context upload.
- Document detector limitations. A regex library alone is not a complete privacy classifier.

### P2 — Authentication and web security
- Single-owner authentication first; never leave memory and conversation endpoints public.
- Secure cookie/session strategy, password hashing or trusted identity provider, CSRF/origin controls, CORS allowlist, request size/rate limits and safe error handling.
- Apply auth checks to every API route, not just the frontend.
- Ensure user isolation in database queries even if MVP starts with one owner.
- Add backup/export/delete controls and document retention.

### P3 — Database and free demo hosting
- Keep SQLite for local/offline mode.
- Add Postgres repository/data-access layer and migrations for hosted mode.
- Do not rely on Render ephemeral local filesystem for SQLite persistence.
- Candidate prototype stack: static frontend on Cloudflare Pages or Render Static Site; FastAPI on Render free web service; managed Postgres on Supabase free tier. Re-check current plan limits, inactivity pauses, storage and terms at deployment time.
- Configure secrets only in host dashboard; TLS; auth; CORS; health check; migrations; backups/export and restart recovery.
- Hosted prototype uses synthetic data only until owner accepts the trust boundary and security review is complete.

### P4 — Budget controls and OpenAI usage
- Add per-request input/output token caps and a hard application-level budget guard.
- Track provider, model, tokens and estimated cost without storing raw prompt content.
- Add an external-processing kill switch and show current provider/mode.
- Show usage against the owner's available promotional credit and its expiry; do not hardcode credit amount or date.
- Monitor API organisation/project Usage and Billing → Credit grants. API credits are separate from ChatGPT plan limits.

### P5 — Useful assistant workflows
- Improve local memory and project retrieval without automatically sending it to providers.
- Add task planning and safe tool execution with permission checks, confirmation for consequential actions, and an audit trail.
- Add web research with source URLs/dates and prompt-injection/untrusted-content protections.
- Keep deterministic engineering tools offline-capable and test formulas.

### P6 — Voice and local intelligence
- Do not treat a cloud audio checkbox as automatic privacy protection.
- Prefer local speech-to-text. Evaluate Malayalam/Manglish quality and CPU/memory constraints before committing to a library/model.
- If temporary cloud STT is offered, state clearly that the entire audio recording is sent to the named provider and require a separate explicit approval for that recording.
- Browser-native speech output can be a first step, with clear browser/device limitations.
- Keep explicit mute/unmute or push-to-talk; no always-on/background capture.
- Benchmark compact quantised local models and plan Pi 5 CPU-only constraints; no claim of equivalence to cloud reasoning.

## 8. Definition of MVP done

The MVP is ready for owner testing when:
- It runs from documented steps on a developer machine.
- It has an owner-only authenticated web UI and protected API routes.
- Local chat history, user-managed memory, knowledge search and engineering tools work.
- External processing is off unless the owner approves a request after a meaningful privacy preview.
- The Privacy Guardian gates every external egress path and has tests that prove raw detected values do not reach the mock provider.
- Ambiguous/high-risk disclosures fail closed.
- The OpenAI key is only in server environment secrets, with usage and spend controls.
- Hosted data survives the expected restart cycle or the app clearly explains any ephemeral behaviour.
- Owner can export/delete stored data and turn external AI off.
- Text/local features remain usable when API credits expire.
- The developer has documented deployment, rollback, backup/export and handover steps.

## 9. Communication checklist for each PR

Every PR should state:
- What user-visible capability changed?
- Which files/modules changed?
- Does this send any new data outside the app? If yes, exactly what and to whom?
- Does it change authentication, permissions, database schema, retention or secrets?
- What tests were added and what exact command passed?
- How can the owner test it from Android?
- How can the change be rolled back?

When uncertain about product behaviour, ask the owner rather than silently changing the product vision or relaxing privacy requirements.
