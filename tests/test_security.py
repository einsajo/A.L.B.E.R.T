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
os.environ.pop("ALBERT_PASSPHRASE", None)
os.environ.pop("ALBERT_MONTHLY_TOKEN_CAP", None)
os.environ.pop("ALBERT_EXTERNAL_DISABLED", None)

from fastapi.testclient import TestClient
from backend import security
from backend.app import app

client = TestClient(app)


class ApiSecurityTests(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("ALBERT_PASSPHRASE", None)
        os.environ.pop("ALBERT_RATE_CHAT_PER_MIN", None)
        security.rate_limiter.reset()
        security._login_failures.clear()

    def test_security_headers_present(self):
        r = client.get("/api/health")
        self.assertEqual(r.headers["x-content-type-options"], "nosniff")
        self.assertIn("default-src 'self'", r.headers["content-security-policy"])

    def test_cross_origin_mutation_rejected(self):
        r = client.post("/api/conversations", json={"title": "x"},
                        headers={"Origin": "https://evil.example.com"})
        self.assertEqual(r.status_code, 403)

    def test_auth_flow(self):
        os.environ["ALBERT_PASSPHRASE"] = "test-secret"
        authed = TestClient(app)
        self.assertEqual(authed.get("/api/conversations").status_code, 401)
        self.assertEqual(authed.post("/api/login", json={"passphrase": "wrong"}).status_code, 403)
        r = authed.post("/api/login", json={"passphrase": "test-secret"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(authed.get("/api/conversations").status_code, 200)
        self.assertEqual(authed.post("/api/logout").status_code, 200)
        self.assertEqual(authed.get("/api/conversations").status_code, 401)

    def test_login_lockout_endpoint(self):
        os.environ["ALBERT_PASSPHRASE"] = "test-secret"
        authed = TestClient(app)
        for _ in range(5):
            authed.post("/api/login", json={"passphrase": "wrong"})
        r = authed.post("/api/login", json={"passphrase": "test-secret"})
        self.assertEqual(r.status_code, 429)

    def test_chat_rate_limit(self):
        os.environ["ALBERT_RATE_CHAT_PER_MIN"] = "2"
        conv = client.post("/api/conversations", json={"title": "rl"}).json()["id"]
        body = {"conversation_id": conv, "message": "explain transformers"}
        client.post("/api/chat", json=body)
        client.post("/api/chat", json=body)
        r = client.post("/api/chat", json=body)
        self.assertEqual(r.status_code, 429)

    def test_usage_endpoint(self):
        r = client.get("/api/usage")
        self.assertEqual(r.status_code, 200)
        self.assertIn("total", r.json())
        self.assertFalse(r.json()["external_disabled"])

    def test_export_delete_import_roundtrip(self):
        mem = client.post("/api/memories", json={"category": "preference",
                                                 "content": "Manglish preferred"}).json()
        exported = client.get("/api/export").json()
        self.assertTrue(any(m["id"] == mem["id"] for m in exported["memories"]))
        client.delete("/api/data")
        self.assertEqual(client.get("/api/memories").json(), [])
        r = client.post("/api/import", json=exported)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(any(m["id"] == mem["id"] for m in client.get("/api/memories").json()))
        self.assertEqual(len(client.get("/api/search", params={"q": "Manglish"}).json()["memories"]), 1)


if __name__ == "__main__":
    unittest.main()
