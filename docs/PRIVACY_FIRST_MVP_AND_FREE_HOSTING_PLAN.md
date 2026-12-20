# Privacy-first MVP and zero-budget deployment plan

**Status:** Agreed product constraints and proposed implementation sequence  
**Updated:** 2026-12-20  
**Applies to:** A.L.B.E.R.T. web MVP and future Raspberry Pi deployment

This document records the non-negotiable privacy direction and a realistic low-cost route to a usable MVP. It supplements the project specification; where older wording sounds like a sensitive request may be sent after a generic confirmation, this document is stricter and takes precedence.

## 1. Product promise

A.L.B.E.R.T. is a personal assistant, not a thin wrapper around a cloud chatbot. Its identity, memory, private knowledge, settings, routing and permissions belong to the user.

### Non-negotiable privacy rules

1. **Local-first:** Prefer deterministic local tools and local processing. Do not send the full conversation or stored memory to an AI provider by default.
2. **Mandatory Privacy Guardian:** Every outbound request to an external AI, search, speech, image, document or tool provider must pass through one central privacy gateway. No adapter or feature may bypass it.
3. **Automatic sensitive-data substitution:** Before external text processing, detect common identifiers and secrets locally and replace them with request-scoped placeholders (for example, `[PERSON_1]`, `[PHONE_1]`, `[EMAIL_1]`). Keep the original-to-placeholder map only locally and only for the lifetime needed to process that request.
4. **No silent disclosure:** Never send an original sensitive value to an external AI company without explicit, informed approval. Approval must identify the destination and show the exact unredacted content/categories that would leave the private boundary.
5. **Fail closed:** If detection is uncertain, a value cannot safely be substituted, or redaction could change the meaning, block the external request and ask the user. Offer a safer redacted alternative where possible.
6. **Minimise context:** Send only the task and the minimum relevant context. Do not attach all chat history, memory, files or project notes automatically.
7. **Safe restoration:** Restore placeholders locally only when useful and permitted. Never return a provider's invented or altered placeholder mapping as though it were verified.
8. **Privacy-aware audit:** Record provider, timestamp, data categories, redaction/approval outcome and token/cost metadata. Do not log raw prompts, original sensitive values, audio or placeholder maps.
9. **No provider failover without permission:** A failed local model or provider must not silently route the request to another external service.
10. **Honest limitations:** Pattern detection is not guaranteed anonymisation. Names in Malayalam/Manglish, indirect identifiers, context and rare secrets can evade automated detection. Redaction reduces exposure; it does not prove anonymity.

### Audio and files need their own treatment

- Text redaction cannot protect raw audio. If audio is uploaded to cloud speech recognition, the entire recording leaves the device/server. A checkbox alone is not equivalent to detecting and removing sensitive spoken details.
- Default direction: local speech-to-text. Until local transcription is implemented and tested, cloud transcription must be disabled by default and require a separate disclosure that the complete audio recording is sent to the named provider.
- Documents, images and attachments must be inspected locally before any external upload. Do not claim a file is safe merely because its extracted text was redacted; embedded images, metadata and layout can contain information too.
- Browser-native speech playback is preferred for the first voice MVP because it can run on the user's device. Do not add cloud TTS without the same privacy review.

## 2. What exists today (repository baseline)

The current main branch contains:
- FastAPI web backend and browser frontend.
- SQLite conversations, manually managed memory and a local FTS5 knowledge library.
- Local deterministic engineering calculators and local-first routing.
- A basic outbound text inspection module (`backend/privacy.py`) with pattern-based aliases for some structured identifiers and high-risk terms.
- An OpenAI adapter and per-request external-processing controls.
- A personality/response-policy layer.

Important gaps:
- The current privacy detector is intentionally limited and is not a complete PII/secret/confidentiality classifier. It does not reliably recognise arbitrary names, addresses, Malayalam/Manglish identifiers or indirect disclosures.
- Sensitive project content and ambiguous high-risk text need stricter fail-closed behaviour and better user-facing disclosure.
- Cloud voice transcription (Milestone 6) is merged with per-recording explicit consent, clear disclosure that the recording goes to OpenAI, no server-side audio storage, and browser-local speech playback. Raw audio cannot be redacted by the text privacy gateway, so this remains a deliberate per-recording exception, not a privacy-safe default. The default direction is still local speech-to-text; present cloud transcription as a convenience, never as the private path. Remaining gaps: no rate limiting on the transcription endpoint, and Malayalam/Manglish transcription accuracy is unverified.
- The app has no production authentication, TLS deployment configuration, robust per-user isolation, or durable hosted storage migration. Do not expose the current app publicly with personal data.

## 3. Zero-budget hosting: what is and is not possible

A hosted backend is still a server, even when its price is $0. The hosting and database companies operate that infrastructure. A free host is not equivalent to running A.L.B.E.R.T. only on a device you control.

**Critical distinction:** If the requirement is that no third-party infrastructure company can access personal data in plaintext, a conventional free hosted FastAPI app with server-side SQLite/Postgres cannot honestly guarantee that. The strongest privacy mode is local execution on a device/server controlled by the user. A free cloud deployment can be used as a test/demo environment with synthetic or non-sensitive data while we build the privacy controls.

### Candidate free stack for a demo

| Layer | Candidate | Why it may fit | Free-tier limitation |
|---|---|---|---|
| Source + CI | GitHub | Keep source, feature branches, PRs and automated tests | Not an application backend |
| Frontend | GitHub Pages or Cloudflare Pages | Free static hosting | Cannot safely hold provider secrets or run this FastAPI app |
| Python API | Render Free Web Service | Runs Python/FastAPI with minimal code changes | Sleeps after 15 minutes idle; cold start can take about a minute; local filesystem is ephemeral and loses SQLite data on restart/redeploy/spin-down; not intended for production |
| Database | Supabase Free Postgres | Durable database service for a small prototype; 500 MB listed on free tier | Free projects can pause after a week of low activity; no automatic backups on the free tier |
| AI | OpenAI API, only after Privacy Guardian | Use the user's existing promotional API credits for approved, minimised, redacted requests | Credits are temporary; usage beyond credits may cost money. Add a hard application-level spend guard and a kill switch |

Official plan details can change. Re-check before deployment:
- Render free services: https://render.com/docs/free
- Supabase pricing: https://supabase.com/pricing
- Supabase free-project pausing: https://supabase.com/docs/guides/platform/free-project-pausing
- Cloudflare Workers pricing: https://www.cloudflare.com/plans/developer-platform-pricing/
- Cloudflare Python/FastAPI support: https://developers.cloudflare.com/workers/languages/python/packages/fastapi/

Render + Supabase is the lowest-friction free demo route for the existing Python app, but it is not a permanent, reliable production hosting guarantee. Render's local SQLite file must not be treated as persistent. The backend must be migrated to a managed database before hosted testing that needs data to survive restarts. The Supabase project itself may pause on inactivity.

Cloudflare Workers with Python/FastAPI is another candidate, but it is a runtime/deployment adaptation rather than a drop-in Uvicorn host. It requires compatible storage such as D1 and separate testing of Python package/runtime compatibility. Do not choose it merely because the request quota looks generous.

### Hosted-data safety rule

Until authentication, authorisation, secure secret handling, database access rules, and a reviewed data-retention/backup plan are implemented:
- use synthetic test accounts and fictional data only;
- do not upload private conversations, personal documents, financial/health information, passwords, API keys or confidential project material;
- do not expose the current unauthenticated app to the public internet;
- do not commit `.env`, credentials, database files or user data to GitHub.

## 4. MVP delivery sequence

The goal is a genuinely usable web MVP at the lowest possible cost, not to deploy every long-term feature immediately.

### Phase 0 — Stabilise the baseline
- Re-run the complete test suite and inspect the open voice PR.
- Keep the feature-branch + PR workflow; never push unreviewed changes directly to `main`.
- Confirm the repository's actual feature list and mark incomplete features honestly.
- Keep API keys in host environment secrets only. Never paste them into chat or commit them.

### Phase 1 — Privacy Guardian (highest priority)
- Define one typed privacy-inspection result: redacted text, categories, risk level, approval requirement and request-scoped alias map.
- Expand local detection for credentials/tokens, emails, phone numbers, URLs/addresses where reliable, and user-defined private terms.
- Treat high-risk domains and uncertain text as blocked pending user review; do not pretend regex-only detection is comprehensive.
- Make every provider adapter accept only an approved Guardian output object, not raw user text.
- Add tests proving that mock providers never receive detected originals, aliases are restored only locally, secrets are not logged, and ambiguous requests fail closed.
- Add a visible privacy preview showing provider, what categories are being sent, what was masked, and the exact content requiring exceptional approval.

### Phase 2 — Secure web MVP
- Add authentication before any public deployment; support one owner account first.
- Add secure session handling, CSRF/origin protections where applicable, request size limits, rate limiting and safe error handling.
- Keep API keys server-side as environment secrets.
- Add a privacy/settings page with external AI disabled by default, provider selection, explicit approval controls and an emergency external-processing kill switch.
- Add a usage dashboard: requests, input/output tokens, estimated cost, remaining configured budget, and a hard monthly/daily cap. Do not rely only on the provider dashboard.
- Add export and delete controls for local memories/conversations.

### Phase 3 — Durable free demo deployment
- Separate static frontend and API configuration so the frontend can target a configurable backend URL.
- Migrate SQLite application data to Postgres for hosted mode; keep SQLite for local/offline mode.
- Deploy the API to a free Python service and the database to a free Postgres tier, after reviewing current limits.
- Configure secrets in the host dashboard, TLS, authentication, CORS allowlist, health checks and safe logs.
- Test cold starts, restarts, database pause/recovery, backup/export and deletion.
- Use synthetic data only until the hosting privacy implications are accepted and the security review is complete.

### Phase 4 — Useful personal-assistant workflows
- Improve local memory retrieval and project context; memory remains user-controlled.
- Add task planning and tool execution with explicit permissions, previews for consequential actions, and an audit trail.
- Add web research as a separate capability with source links and untrusted-page handling.
- Keep local deterministic engineering tools available without internet or API credits.

### Phase 5 — Voice, offline intelligence and Pi preparation
- Keep explicit mute/unmute or push-to-talk; no always-on recording by default.
- Implement local speech recognition before presenting voice as private/offline. Evaluate Malayalam and Manglish accuracy on-device.
- Keep browser-local speech playback as the initial output path.
- Benchmark small quantised local models on available hardware; later validate on the Raspberry Pi 5 (16 GB, CPU-only).
- Ensure local memory, privacy controls and core utilities continue to work when cloud credits expire or internet is unavailable.

## 5. Cost-control rules

- $0 hosting is for prototype/testing and has cold-start, quota, inactivity and durability trade-offs.
- Do not use paid AI by default. Route deterministic tasks locally first.
- Keep external AI disabled unless the user approves the request after seeing the privacy preview.
- Add a hard spend cap in the backend, a per-request token ceiling and a one-click provider kill switch before real usage.
- Use the existing promotional credits only for measured development/evaluation; do not build a permanent dependency on them.
- Never use a keep-alive ping to disguise a free-tier service's inactivity policy or imply guaranteed uptime.
- If free hosting proves too unreliable, the no-monthly-hosting-cost fallback is to run the backend locally on a computer the user controls and access it only on a trusted private network. A future Raspberry Pi can replace that machine.

## 6. Definition of a usable first MVP

A first usable MVP is complete when:
- The user can securely sign in to a web interface.
- Local chat history, user-managed memory, knowledge search and engineering tools work.
- External AI requests show a privacy preview, automatically substitute detected sensitive values, and fail closed when uncertain.
- No original sensitive text reaches an external AI provider without explicit, informed approval.
- The user can disable external processing entirely.
- API usage and budget limits are visible and enforced.
- Data survives expected host restarts in hosted demo mode, or the app clearly warns when running in ephemeral/local-only mode.
- Text chat remains usable without API credits. Voice is optional until local/private speech recognition is ready.
- The app clearly distinguishes what runs locally, what is hosted by a third party, and what is sent to an AI provider.

This is a staged MVP. It does not claim complete anonymisation, production-grade availability on free tiers, or human-like consciousness.
