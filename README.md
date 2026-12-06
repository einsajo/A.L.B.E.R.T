# A.L.B.E.R.T.

A.L.B.E.R.T. is a privacy-conscious personal AI companion designed for a future Raspberry Pi 5 (16 GB, ARM64) deployment. Development currently happens through GitHub; the Pi is a target platform, not the current host.

## Milestone 2

This milestone introduces a provider-independent chat orchestration layer, an OpenAI adapter, request-scoped privacy inspection, stronger confirmation for potentially sensitive content, and automated tests using a network-free mock provider.

### Run locally

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Add your OpenAI key to .env on the server only.
uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Never put an API key in frontend code, chat, or Git.

## Privacy boundary

- Every cloud request requires fresh, per-request approval.
- Potentially sensitive phrases in the current message or recent conversation context require a second confirmation.
- Common email addresses, phone-like strings, API-key-like tokens, and IPv4 addresses are replaced with request-scoped aliases before provider transmission.
- Aliases are restored locally in the response. Original user content and restored assistant content are stored in the local SQLite database.
- Only the current conversation's latest 12 messages are considered; unrelated conversations and local files are not read.
- If inspection/confirmation fails, the provider is not called. There is no automatic provider fallback.
- Provider errors are mapped to safe messages; raw prompts and provider exception text are not logged by the adapter.

**Important limitations:** Pattern-based detection is not guaranteed anonymization. It may miss names, contextual identifiers, secrets in images/files, and Malayalam-script or Manglish identifiers. The high-risk phrase list is intentionally conservative but is not a complete classifier. Review the text yourself before approving cloud processing. A sensitive-content confirmation is an explicit override, not a claim that the data has been made safe.

## Provider architecture

The chat service depends on a small provider interface. OpenAI is the only configured production adapter in this milestone; a mock adapter is used in tests. No local model adapter or automatic cloud/local routing is enabled yet.

## API

- GET /api/health
- GET /api/conversations
- POST /api/conversations
- GET /api/conversations/{id}/messages
- POST /api/chat

## Tests

Run `python -m pytest -q`. Tests cover privacy redaction and restoration, high-risk confirmation, no provider call without approval, redacted provider payloads, local persistence, provider failures, and API guardrails.

## Current limitations

Authentication, secure remote access, encrypted backups, full multilingual privacy detection, local inference, project/document memory, voice/STT/TTS, and Raspberry Pi hardware validation are not implemented. Do not expose this development server directly to the public internet. External Google Fonts are referenced by the stylesheet; remove that import for a fully offline/self-contained UI.
