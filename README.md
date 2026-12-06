# A.L.B.E.R.T.
Privacy-conscious personal AI companion designed for a future Raspberry Pi 5 (16 GB, ARM64). Development is through GitHub; the Pi is a target platform.

## Milestone 3: Memory and Knowledge
- Local SQLite memory with user-managed personal, preference, project, and communication categories.
- Add, edit, search, and delete memories. No automatic chat extraction or saving.
- Local text knowledge library with SQLite FTS5 full-text search.
- Memory and knowledge are not automatically sent to OpenAI or injected into chat context.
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

## Voice privacy requirement (planned, not implemented)
Voice must have an explicit software mute/unmute control, a persistent visible microphone-active indicator, and no capture/processing while muted. Unmute must be deliberate; no background listening by default. Future Pi hardware should include a physical microphone mute that electrically disconnects or disables microphone input, not merely a software toggle. Do not retain raw audio by default. External STT/TTS must be disclosed and pass through the privacy gateway and explicit consent. Text remains available when muted/offline.

## Limits
No automatic memory extraction, ChatGPT export importer, file/PDF upload, semantic search, auth, encryption, backup UI, voice, or Pi hardware validation yet. Pattern-based privacy inspection is not guaranteed anonymization.
