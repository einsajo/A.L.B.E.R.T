import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_tmp = tempfile.TemporaryDirectory()
os.environ["ALBERT_DB_PATH"] = str(Path(_tmp.name) / "test.db")
os.environ.pop("OPENAI_API_KEY", None)

from backend.personality import system_prompt
from backend.providers import MockProvider
from backend.service import run_chat


class PersonalityPromptTests(unittest.TestCase):
    def test_identity_and_no_impersonation(self):
        prompt = system_prompt()
        self.assertIn("A.L.B.E.R.T.", prompt)
        self.assertIn("never impersonate", prompt)
        self.assertIn("replaceable engine", prompt)

    def test_character_balance_is_specified(self):
        prompt = system_prompt()
        self.assertIn("60% approachable companion", prompt)
        self.assertIn("J.A.R.V.I.S.", prompt)
        self.assertIn("overenthusiastic chatbot language", prompt)

    def test_language_policy(self):
        prompt = system_prompt()
        self.assertIn("Malayalam", prompt)
        self.assertIn("Manglish", prompt)
        self.assertIn("Match the user's language", prompt)

    def test_honesty_policy(self):
        prompt = system_prompt()
        self.assertIn("uncertainty", prompt)
        self.assertIn("Never claim you searched, calculated, generated, or executed", prompt)

    def test_engineering_policy(self):
        prompt = system_prompt()
        self.assertIn("electrical and electronics engineering", prompt)
        self.assertIn("assumptions", prompt)
        self.assertIn("mains voltage", prompt)

    def test_programming_policy(self):
        prompt = system_prompt()
        self.assertIn("senior programmer", prompt)
        self.assertIn("Never invent APIs", prompt)
        self.assertIn("JavaScript", prompt)
        self.assertIn("privacy gateway", prompt)

    def test_alias_guidance_is_present(self):
        prompt = system_prompt()
        self.assertIn("[EMAIL_1]", prompt)
        self.assertIn("never ask the user to reveal them", prompt)

    def test_prompt_is_deterministic(self):
        self.assertEqual(system_prompt(), system_prompt())


class ServiceIntegrationTests(unittest.TestCase):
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
            CREATE TABLE knowledge_documents(id TEXT PRIMARY KEY, title TEXT, content TEXT,
                source_name TEXT DEFAULT 'manual note', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE VIRTUAL TABLE knowledge_fts USING fts5(document_id UNINDEXED, title, content);
            CREATE TABLE usage_log(id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP, provider TEXT NOT NULL,
                model TEXT, input_tokens INTEGER DEFAULT 0, output_tokens INTEGER DEFAULT 0);
            INSERT INTO conversations(id,title) VALUES ('c1','test');
        """)
        return conn

    def test_provider_receives_personality_system_prompt(self):
        conn = self._db()
        provider = MockProvider("Understood")
        run_chat(conn, "c1", "explain buck converters", True, False, provider)
        system_message = provider.last_messages[0]
        self.assertEqual(system_message["role"], "system")
        self.assertIn("A.L.B.E.R.T.", system_message["content"])
        self.assertIn("Manglish", system_message["content"])

    def test_local_replies_do_not_use_the_model_but_stay_in_character(self):
        conn = self._db()
        result = run_chat(conn, "c1", "help", False, False, None)
        self.assertEqual(result["execution"]["mode"], "local_tools")
        self.assertIn("your server", result["reply"])


if __name__ == "__main__":
    unittest.main()
