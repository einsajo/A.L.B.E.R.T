# A.L.B.E.R.T.
Privacy-conscious personal AI companion designed for a future Raspberry Pi 5 (16 GB, ARM64). Development is through GitHub; the Pi is a target platform.

## Milestone 7: Programmer capability, memory in chat, session approval
- New programming policy in the personality layer: careful senior programmer across Python, C, C++, embedded C, JavaScript/TypeScript (reads Rust/Go/Java); minimal runnable examples, stated environment and assumptions, no invented APIs, security/concurrency pitfalls flagged, focused tests suggested. When working on A.L.B.E.R.T. itself, the privacy gateway, local-first routing, and provider independence are non-negotiable.
- Memory now works in chat: up to 3 FTS-relevant memory snippets (max 300 chars each) are included in external requests after redaction, marked as owner-provided facts. Never the full memory store. Disable with `ALBERT_MEMORY_IN_CHAT=off`. The reply's privacy line shows how many memories were used.
- Session-level external approval: one checkbox approves OpenAI for the rest of the browser-tab session (stored in sessionStorage only). Sensitive-content confirmation still asks every time; local tools never need approval.
- Friend-review fixes: Malayalam voice-detection regex was doubly-escaped and matched English instead of Malayalam (now fixed); "A.L.B.E.R." typo corrected; voice consent now resets after every recording.

## Milestone 6: Consent-controlled voice
- Push-to-talk recording only: no background listening, visible MIC OFF/RECORDING indicator, microphone released when recording stops.
- One-shot transcription: audio goes to OpenAI only with an explicit per-recording consent checkbox and disclosure; recordings are never stored server-side (10 MB limit, audio MIME required).
- Speech playback uses the browser's installed voices and stays on the device; Malayalam replies select an ml-IN voice.
- Note: raw audio cannot be redacted by the text privacy gateway; cloud transcription is a disclosed convenience, not the private path. Local STT remains the plan.

## Milestone 5: Personality and response policy
- Stable, model-independent personality layer in `backend/personality.py` (specification section 2).
- Every provider receives the same composed system prompt: identity, 60/40 companion–J.A.R.V.I.S. character, English/Malayalam/Manglish language policy, honesty rules (facts vs assumptions vs uncertainty), engineering practice (assumptions, units, safety), and privacy behaviour.
- Privacy-gateway aliases such as [EMAIL_1] are handled naturally by instruction, so redaction stays invisible in conversation.
- Tests assert the prompt content and that every provider call receives it; the prompt is deterministic across calls and providers.

## Milestone 4: Local routing and engineering tools
- Local-first routing: deterministic questions are answered on-device with no provider, no approval prompt, and no network use.
- Deterministic engineering toolkit: Ohm's law and power, voltage dividers, LED resistor selection with nearest E24 value, series/parallel resistor and capacitor networks, RC time constants, and battery runtime estimates. Results show formulas, units, assumptions, and safety notes for hazardous voltages.
- Chat can search the local memory and knowledge library and report server diagnostics; say "help" in chat to list local capabilities.
- Execution mode (local vs external) is recorded per message and shown in the chat UI.
- New Engineering workspace tab with form-based calculators, also exposed at `POST /api/engineering`.
- Chat works without an API key for everything local. Open-ended questions still require per-request external approval and pass through the privacy gateway; unconfigured providers fail closed with guidance.

## Milestone 3: Memory and Knowledge
- Local SQLite memory with user-managed personal, preference, project, and communication categories.
- Add, edit, search, and delete memories. No automatic chat extraction or saving.
- Local text knowledge library with SQLite FTS5 full-text search.
- Memory and knowledge are user-managed; nothing is extracted automatically. (Milestone 7 adds minimised, redacted, relevant-memory injection into approved external requests — see above.)
- Responsive Chat, Memory, and Knowledge workspaces.

## Run locally
Python 3.10+:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.app:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000.

## Android phone test on trusted private Wi-Fi
1. Run `uvicorn backend.app:app --host 0.0.0.0 --port 8000` on your computer.
2. Find that computer's private LAN IPv4 address (e.g. 192.168.x.x).
3. On Android Chrome open `http://COMPUTER-LAN-IP:8000`.
4. Both devices must be on trusted home Wi-Fi. Allow port 8000 in the computer firewall for private networks only.
5. Do not use public Wi-Fi or port-forward this development server.

**Security warning:** Authentication and TLS are not implemented. Anyone on the reachable LAN may access chats, memories, and documents. The normal localhost bind is safest; use 0.0.0.0 only temporarily on a trusted isolated home network.

## Voice privacy rules (implemented in Milestone 6, standing requirements)
Voice keeps an explicit push-to-talk control, a persistent visible microphone-active indicator, and no capture while not recording. No background listening by default. Future Pi hardware should include a physical microphone mute that electrically disconnects or disables microphone input, not merely a software toggle. Raw audio is not retained by default. External STT is disclosed and requires explicit per-recording consent; text remains available when voice is unavailable.

## Limits
No automatic memory extraction, ChatGPT export importer, file/PDF upload, semantic search, web research, image tools, local LLM inference, local speech-to-text, auth, encryption, backup UI, or Pi hardware validation yet. Pattern-based privacy inspection is not guaranteed anonymization, and chat-based engineering parsing is conservative by design; ambiguous questions ask for missing inputs instead of guessing.

## Privacy-first MVP and free hosting plan

The non-negotiable privacy rules, current implementation gaps, staged MVP roadmap, and zero-budget hosting trade-offs are documented in [Privacy-first MVP and zero-budget deployment plan](docs/PRIVACY_FIRST_MVP_AND_FREE_HOSTING_PLAN.md). This plan supersedes any older wording that could be read as allowing sensitive content to leave A.L.B.E.R.T. after generic consent. Free hosting is for a synthetic-data demo until authentication, durable storage, and the privacy/security review are complete.

## Developer handoff

Before implementing the MVP, read [Developer handoff guide](docs/DEVELOPER_HANDOFF.md). It explains the product vision, current code flow, existing and missing functionality, local setup, tests, GitHub collaboration, OpenAI project-key handling, security boundaries, and the ordered implementation backlog.
