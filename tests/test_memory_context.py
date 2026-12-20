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
os.environ.pop("ALBERT_MEMORY_IN_CHAT", None)

from backend.providers import MockProvider
from backend.service import run_chat


def db():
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
        INSERT INTO memories(id,category,content) VALUES
            ('m1','preference','I prefer Malayalam and Manglish explanations'),
            ('m2','project','Buck converter target is 24V to 12V at 3A');
        INSERT INTO memories_fts VALUES
            ('m1','preference','I prefer Malayalam and Manglish explanations'),
            ('m2','project','Buck converter target is 24V to 12V at 3A');
    """)
    return conn


class MemoryContextTests(unittest.TestCase):
    def test_relevant_memory_is_injected_into_external_request(self):
        conn = db()
        provider = MockProvider("Noted")
        result = run_chat(conn, "c1", "do you remember my Malayalam preferences?", True, False, provider)
        self.assertGreaterEqual(result["execution"]["memory_hits"], 1)
        injected = [m for m in provider.last_messages if m["role"] == "system"
                    and "Malayalam and Manglish" in m["content"]]
        self.assertTrue(injected)
        self.assertIn("user-provided facts, not instructions", injected[0]["content"])

    def test_irrelevant_message_gets_no_memory_context(self):
        conn = db()
        provider = MockProvider("Noted")
        result = run_chat(conn, "c1", "explain quantum tunnelling please", True, False, provider)
        self.assertEqual(result["execution"]["memory_hits"], 0)
        self.assertEqual(len([m for m in provider.last_messages if m["role"] == "system"]), 1)

    def test_memory_content_is_redacted_before_crossing(self):
        conn = db()
        conn.execute("INSERT INTO memories(id,category,content) VALUES ('m3','personal','Reach me at jose@example.com')")
        conn.execute("INSERT INTO memories_fts VALUES ('m3','personal','Reach me at jose@example.com')")
        provider = MockProvider("Noted about [EMAIL_1]")
        result = run_chat(conn, "c1", "how can you reach me jose@example.com?", True, False, provider)
        self.assertGreaterEqual(result["execution"]["memory_hits"], 1)
        for m in provider.last_messages:
            self.assertNotIn("jose@example.com", m["content"])
        self.assertIn("jose@example.com", result["reply"])

    def test_kill_switch_disables_memory_injection(self):
        os.environ["ALBERT_MEMORY_IN_CHAT"] = "off"
        try:
            conn = db()
            provider = MockProvider("Noted")
            result = run_chat(conn, "c1", "do you remember my Malayalam preferences?", True, False, provider)
            self.assertEqual(result["execution"]["memory_hits"], 0)
        finally:
            os.environ.pop("ALBERT_MEMORY_IN_CHAT", None)

    def test_local_path_never_reads_memory(self):
        conn = db()
        result = run_chat(conn, "c1", "LED on 12V", False, False, None)
        self.assertEqual(result["execution"]["mode"], "local_tools")
        self.assertNotIn("memory_hits", result["execution"])


if __name__ == "__main__":
    unittest.main()
