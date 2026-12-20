import os
import sqlite3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend import security, usage
from backend.providers import MockProvider
from backend.service import run_chat


def service_db():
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


class BudgetTests(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("ALBERT_MONTHLY_TOKEN_CAP", None)
        os.environ.pop("ALBERT_EXTERNAL_DISABLED", None)

    def test_usage_is_recorded_per_external_call(self):
        conn = service_db()
        run_chat(conn, "c1", "explain transformers", True, False, MockProvider("ok"))
        totals = usage.month_total(conn)
        self.assertEqual(totals["total"], 0)  # mock reports zero tokens
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM usage_log").fetchone()[0], 1)
        self.assertEqual(conn.execute("SELECT provider FROM usage_log").fetchone()["provider"], "mock")

    def test_budget_cap_blocks_external_when_reached(self):
        os.environ["ALBERT_MONTHLY_TOKEN_CAP"] = "10"
        conn = service_db()
        conn.execute("INSERT INTO usage_log(provider, model, input_tokens, output_tokens) "
                     "VALUES ('openai', 'm', 8, 4)")
        provider = MockProvider()
        with self.assertRaises(Exception) as ctx:
            run_chat(conn, "c1", "explain transformers", True, False, provider)
        self.assertEqual(getattr(ctx.exception, "status_code", None), 503)
        self.assertIsNone(provider.last_messages)

    def test_kill_switch_blocks_external(self):
        os.environ["ALBERT_EXTERNAL_DISABLED"] = "1"
        conn = service_db()
        provider = MockProvider()
        with self.assertRaises(Exception) as ctx:
            run_chat(conn, "c1", "explain transformers", True, False, provider)
        self.assertEqual(getattr(ctx.exception, "status_code", None), 503)
        self.assertIsNone(provider.last_messages)

    def test_budget_and_kill_switch_do_not_block_local_tools(self):
        os.environ["ALBERT_MONTHLY_TOKEN_CAP"] = "1"
        os.environ["ALBERT_EXTERNAL_DISABLED"] = "1"
        conn = service_db()
        result = run_chat(conn, "c1", "LED on 12V", False, False, None)
        self.assertEqual(result["execution"]["mode"], "local_tools")


class SecurityHelperTests(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("ALBERT_PASSPHRASE", None)
        security._login_failures.clear()

    def test_passphrase_compare_and_disabled_mode(self):
        self.assertFalse(security.auth_enabled())
        self.assertFalse(security.check_passphrase("anything"))
        os.environ["ALBERT_PASSPHRASE"] = "correct horse"
        self.assertTrue(security.auth_enabled())
        self.assertTrue(security.check_passphrase("correct horse"))
        self.assertFalse(security.check_passphrase("wrong"))

    def test_session_lifecycle(self):
        conn = service_db()
        conn.execute("CREATE TABLE sessions(token_hash TEXT PRIMARY KEY, "
                     "created_at TEXT DEFAULT CURRENT_TIMESTAMP, expires_at TEXT NOT NULL)")
        token = security.create_session(conn)
        self.assertTrue(security.verify_session(conn, token))
        security.delete_session(conn, token)
        self.assertFalse(security.verify_session(conn, token))
        self.assertFalse(security.verify_session(conn, None))

    def test_login_lockout_after_five_failures(self):
        self.assertFalse(security.login_locked("1.2.3.4"))
        for _ in range(5):
            security.record_login_failure("1.2.3.4")
        self.assertTrue(security.login_locked("1.2.3.4"))
        security.clear_login_failures("1.2.3.4")
        self.assertFalse(security.login_locked("1.2.3.4"))

    def test_rate_limiter(self):
        limiter = security.RateLimiter()
        self.assertTrue(limiter.allow("/api/chat", "1.2.3.4", 2))
        self.assertTrue(limiter.allow("/api/chat", "1.2.3.4", 2))
        self.assertFalse(limiter.allow("/api/chat", "1.2.3.4", 2))
        self.assertTrue(limiter.allow("/api/chat", "5.6.7.8", 2))


if __name__ == "__main__":
    unittest.main()
