import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_tmp = tempfile.TemporaryDirectory()
os.environ["ALBERT_DB_PATH"] = str(Path(_tmp.name) / "test.db")
os.environ.pop("OPENAI_API_KEY", None)

from fastapi.testclient import TestClient
from backend.app import app
from backend.privacy import inspect_outbound
from backend.providers import MockProvider
from backend.service import run_chat
import sqlite3

client = TestClient(app)


class PrivacyTests(unittest.TestCase):
    def test_email_and_phone_are_replaced(self):
        result = inspect_outbound("Mail me at alex@example.com or call +1 415 555 0100")
        self.assertNotIn("alex@example.com", result.text)
        self.assertNotIn("+1 415 555 0100", result.text)
        self.assertIn("[EMAIL_1]", result.text)
        self.assertEqual(result.restore(result.text), "Mail me at alex@example.com or call +1 415 555 0100")

    def test_api_key_pattern_is_redacted(self):
        secret = "sk-" + "A" * 24
        result = inspect_outbound("key " + secret)
        self.assertNotIn(secret, result.text)
        self.assertIn("api_key", result.categories)

    def test_high_risk_phrase_requires_stronger_confirmation(self):
        result = inspect_outbound("This is my private key, please inspect it")
        self.assertTrue(result.sensitive)


class ServiceTests(unittest.TestCase):
    def _db(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE conversations(id TEXT PRIMARY KEY, title TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE messages(id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT, role TEXT, content TEXT, mode TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE memories(id TEXT PRIMARY KEY, category TEXT, content TEXT,
                source TEXT DEFAULT 'user', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE VIRTUAL TABLE memories_fts USING fts5(memory_id UNINDEXED, category, content);
            CREATE TABLE usage_log(id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP, provider TEXT NOT NULL,
                model TEXT, input_tokens INTEGER DEFAULT 0, output_tokens INTEGER DEFAULT 0);
            INSERT INTO conversations(id,title) VALUES ('c1','test');
        """)
        return conn

    def test_unapproved_never_calls_provider(self):
        conn = self._db()
        provider = MockProvider()
        with self.assertRaises(Exception):
            run_chat(conn, "c1", "hello", False, False, provider)
        self.assertIsNone(provider.last_messages)

    def test_sensitive_context_requires_confirmation(self):
        conn = self._db()
        conn.execute("INSERT INTO messages(conversation_id,role,content) VALUES ('c1','user','My password is abc')")
        provider = MockProvider()
        with self.assertRaises(Exception):
            run_chat(conn, "c1", "hello", True, False, provider)
        self.assertIsNone(provider.last_messages)

    def test_provider_receives_redacted_data_and_local_store_keeps_original(self):
        conn = self._db()
        provider = MockProvider("I will use [EMAIL_1] in the reply")
        result = run_chat(conn, "c1", "Contact alex@example.com", True, False, provider)
        self.assertNotIn("alex@example.com", provider.last_messages[-1]["content"])
        self.assertIn("alex@example.com", result["reply"])
        stored = conn.execute("SELECT content FROM messages WHERE role='user'").fetchone()[0]
        self.assertEqual(stored, "Contact alex@example.com")

    def test_provider_failure_does_not_store_message(self):
        class Broken:
            name = "broken"
            def complete(self, messages):
                from backend.providers import ProviderError
                raise ProviderError("offline")
        conn = self._db()
        with self.assertRaises(Exception):
            run_chat(conn, "c1", "hello", True, False, Broken())
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 0)


class ApiTests(unittest.TestCase):
    def test_health_without_key(self):
        r = client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["api_key_configured"])
        self.assertEqual(r.json()["privacy_gateway"], "enabled")

    def test_create_and_list(self):
        x = client.post("/api/conversations", json={"title": "Test"})
        self.assertEqual(x.status_code, 200)
        self.assertTrue(any(y["id"] == x.json()["id"] for y in client.get("/api/conversations").json()))

    def test_requires_external_approval(self):
        x = client.post("/api/conversations", json={"title": "Test"})
        r = client.post("/api/chat", json={"conversation_id": x.json()["id"], "message": "Hi", "approve_external": False})
        self.assertEqual(r.status_code, 403)

    def test_missing_key_fails_closed(self):
        x = client.post("/api/conversations", json={"title": "Test"})
        r = client.post("/api/chat", json={"conversation_id": x.json()["id"], "message": "Hi", "approve_external": True})
        self.assertEqual(r.status_code, 503)

    def test_voice_transcription_requires_explicit_audio_consent(self):
        r = client.post("/api/voice/transcribe", data={"consent_external_audio": "false"},
                        files={"audio": ("voice.webm", b"fake-audio", "audio/webm")})
        self.assertEqual(r.status_code, 403)

    def test_voice_transcription_requires_configured_provider(self):
        r = client.post("/api/voice/transcribe", data={"consent_external_audio": "true"},
                        files={"audio": ("voice.webm", b"fake-audio", "audio/webm")})
        self.assertEqual(r.status_code, 503)

    def test_voice_transcription_rejects_non_audio(self):
        r = client.post("/api/voice/transcribe", data={"consent_external_audio": "true"},
                        files={"audio": ("voice.txt", b"not audio", "text/plain")})
        self.assertEqual(r.status_code, 415)

    def test_unknown_conversation(self):
        self.assertEqual(client.get("/api/conversations/nope/messages").status_code, 404)


if __name__ == "__main__":
    unittest.main()
