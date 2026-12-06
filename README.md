# A.L.B.E.R.T.

Milestone 1 establishes a responsive browser chat, FastAPI backend, local SQLite conversation history, and OpenAI as the initial AI provider.

## Run locally

Requires Python 3.10+ and an OpenAI API key with API billing/credits enabled.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set OPENAI_API_KEY
uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Keep the key server-side; never paste it into the browser or commit it. Local conversation data is stored under data/ and ignored by Git.

## Privacy behaviour

Each chat submission requires explicit approval. Only the current message and up to 12 recent messages from that same conversation are sent to OpenAI. No other conversations, uploaded files, or local documents are included. The approval checkbox resets after each request. Do not expose this development server directly to the public internet; authentication and secure remote access are future work.

## API

- GET /api/health
- GET /api/conversations
- POST /api/conversations
- GET /api/conversations/{id}/messages
- POST /api/chat

## Tests

Run `pytest -q`. Automated tests cover health status, conversation creation/listing, mandatory external-processing approval, missing API key handling, and unknown conversations. Live OpenAI integration requires a configured key and is not exercised by the default suite.

## Current limitations

This is the first foundation, not the complete product. It does not yet include authentication, a full privacy inspection/redaction gateway, local inference, project/document memory, semantic search, research, image generation, voice, or Raspberry Pi deployment automation. Do not treat this development release as an internet-facing production service.
