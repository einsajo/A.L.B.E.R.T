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

from fastapi.testclient import TestClient
from backend import engineering
from backend.app import app
from backend.providers import MockProvider
from backend.service import run_chat

client = TestClient(app)


class EngineeringMathTests(unittest.TestCase):
    def test_parse_si_value(self):
        self.assertEqual(engineering.parse_si_value("4.7k"), 4700)
        self.assertEqual(engineering.parse_si_value("2M"), 2e6)
        self.assertAlmostEqual(engineering.parse_si_value("100u"), 1e-4)
        self.assertEqual(engineering.parse_si_value("12"), 12.0)
        with self.assertRaises(ValueError):
            engineering.parse_si_value("abc")

    def test_nearest_e24(self):
        self.assertEqual(engineering.nearest_e24(500), 510)
        self.assertEqual(engineering.nearest_e24(1000), 1000)

    def test_ohms_law(self):
        result = engineering.ohms_law(voltage=12, current=2)
        self.assertEqual(result["outputs"]["resistance_ohm"], 6)
        self.assertEqual(result["outputs"]["power_w"], 24)
        with self.assertRaises(ValueError):
            engineering.ohms_law(voltage=12)

    def test_voltage_divider(self):
        result = engineering.voltage_divider(12, 10000, 4700)
        self.assertAlmostEqual(result["outputs"]["vout_v"], 12 * 4700 / 14700, places=4)
        self.assertTrue(result["assumptions"])
        self.assertIsNone(result["safety"])

    def test_led_resistor(self):
        result = engineering.led_resistor(12, 2.0, 0.02)
        self.assertEqual(result["outputs"]["resistance_ohm"], 500)
        self.assertEqual(result["outputs"]["nearest_e24_ohm"], 510)
        with self.assertRaises(ValueError):
            engineering.led_resistor(3.0, 3.4, 0.02)

    def test_series_parallel(self):
        self.assertEqual(engineering.series_resistance([1000, 2200])["outputs"]["total_resistance_ohm"], 3200)
        self.assertEqual(engineering.parallel_resistance([1000, 1000])["outputs"]["total_resistance_ohm"], 500)
        self.assertAlmostEqual(engineering.capacitors_series([100e-6, 100e-6])["outputs"]["total_capacitance_f"], 50e-6)
        self.assertAlmostEqual(engineering.capacitors_parallel([100e-6, 220e-6])["outputs"]["total_capacitance_f"], 320e-6)

    def test_rc_and_battery(self):
        result = engineering.rc_time_constant(10000, 100e-6)
        self.assertAlmostEqual(result["outputs"]["tau_s"], 1.0)
        self.assertAlmostEqual(result["outputs"]["charge_95pct_s"], 3.0)
        self.assertEqual(engineering.battery_runtime(2000, 500)["outputs"]["runtime_hours"], 4)

    def test_safety_note_on_hazardous_voltage(self):
        self.assertTrue(engineering.voltage_divider(230, 100000, 10000)["safety"])
        self.assertIsNone(engineering.voltage_divider(12, 10000, 4700)["safety"])


class RoutingTests(unittest.TestCase):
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

    def test_led_query_runs_locally_without_approval_or_provider(self):
        conn = self._db()
        result = run_chat(conn, "c1", "what resistor for an LED on 12V?", False, False, None)
        self.assertIn("500", result["reply"])
        self.assertIn("Formula", result["reply"])
        self.assertEqual(result["execution"]["mode"], "local_tools")
        self.assertFalse(result["privacy"]["external"])
        mode = conn.execute("SELECT mode FROM messages WHERE role='assistant'").fetchone()[0]
        self.assertEqual(mode, "local_tools")

    def test_voltage_divider_query(self):
        conn = self._db()
        result = run_chat(conn, "c1", "voltage divider 12V 10k 4.7k", False, False, None)
        self.assertIn("vout = 3.83", result["reply"])

    def test_help_and_diagnostics_run_locally(self):
        conn = self._db()
        self.assertIn("Here is what I can do", run_chat(conn, "c1", "help", False, False, None)["reply"])
        self.assertIn("Local diagnostics", run_chat(conn, "c1", "server status", False, False, None)["reply"])

    def test_local_library_search(self):
        conn = self._db()
        conn.execute("INSERT INTO memories(id,category,content) VALUES ('m1','preference','Regulated voltage notes')")
        conn.execute("INSERT INTO memories_fts VALUES ('m1','preference','Regulated voltage notes')")
        result = run_chat(conn, "c1", "search my notes for voltage", False, False, None)
        self.assertIn("Regulated voltage notes", result["reply"])
        self.assertEqual(result["execution"]["mode"], "local_tools")

    def test_generic_message_still_requires_approval(self):
        conn = self._db()
        provider = MockProvider()
        with self.assertRaises(Exception):
            run_chat(conn, "c1", "explain quantum tunneling", False, False, provider)
        self.assertIsNone(provider.last_messages)

    def test_external_path_still_works_and_records_mode(self):
        conn = self._db()
        provider = MockProvider("A composed answer")
        result = run_chat(conn, "c1", "explain quantum tunneling", True, False, provider)
        self.assertEqual(result["reply"], "A composed answer")
        self.assertEqual(result["execution"]["mode"], "external_openai")
        mode = conn.execute("SELECT mode FROM messages WHERE role='assistant'").fetchone()[0]
        self.assertEqual(mode, "external_openai")

    def test_led_defaults_are_stated_as_assumptions(self):
        conn = self._db()
        result = run_chat(conn, "c1", "LED on 5V", False, False, None)
        self.assertIn("2.0 V", result["reply"])
        self.assertIn("20 mA", result["reply"])

    def test_missing_inputs_ask_instead_of_guessing(self):
        conn = self._db()
        result = run_chat(conn, "c1", "what resistor do I need for an LED?", False, False, None)
        self.assertIn("supply voltage", result["reply"])


class EngineeringApiTests(unittest.TestCase):
    def test_led_endpoint(self):
        r = client.post("/api/engineering", json={"tool": "led_resistor", "inputs": {"supply_voltage": 12}})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["outputs"]["resistance_ohm"], 500)
        self.assertEqual(r.json()["outputs"]["nearest_e24_ohm"], 510)
        self.assertTrue(r.json()["assumptions"])

    def test_unknown_tool(self):
        r = client.post("/api/engineering", json={"tool": "warp_drive", "inputs": {}})
        self.assertEqual(r.status_code, 404)

    def test_invalid_inputs_fail_with_422(self):
        r = client.post("/api/engineering", json={"tool": "led_resistor",
                                                  "inputs": {"supply_voltage": 3.0, "forward_voltage": 3.4}})
        self.assertEqual(r.status_code, 422)

    def test_chat_local_without_key_or_approval(self):
        conv = client.post("/api/conversations", json={"title": "Local"})
        r = client.post("/api/chat", json={"conversation_id": conv.json()["id"],
                                           "message": "LED on 12V"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["execution"]["mode"], "local_tools")
        self.assertIn("500", r.json()["reply"])
        messages = client.get(f"/api/conversations/{conv.json()['id']}/messages").json()
        self.assertEqual(messages[-1]["mode"], "local_tools")

    def test_chat_unapproved_external_still_fails_closed(self):
        conv = client.post("/api/conversations", json={"title": "External"})
        r = client.post("/api/chat", json={"conversation_id": conv.json()["id"],
                                           "message": "explain quantum tunneling"})
        self.assertEqual(r.status_code, 403)


if __name__ == "__main__":
    unittest.main()
