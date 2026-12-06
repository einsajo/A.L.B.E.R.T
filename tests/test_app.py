import os
import tempfile
import unittest
from pathlib import Path

TEMP_DIR = tempfile.TemporaryDirectory()
os.environ["ALBERT_DB_PATH"] = str(Path(TEMP_DIR.name) / "test.db")
os.environ.pop("OPENAI_API_KEY", None)

from fastapi.testclient import TestClient
from backend.app import app

client = TestClient(app)


class CoreApiTests(unittest.TestCase):
    def test_health_does_not_require_api_key(self):
        response = client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["provider"], "openai")
        self.assertFalse(response.json()["api_key_configured"])

    def test_create_and_list_conversation(self):
        created = client.post("/api/conversations", json={"title": "Test project"})
        self.assertEqual(created.status_code, 200)
        conversation_id = created.json()["id"]
        listed = client.get("/api/conversations")
        self.assertTrue(any(item["id"] == conversation_id for item in listed.json()))

    def test_external_request_requires_explicit_approval(self):
        created = client.post("/api/conversations", json={"title": "Approval test"})
        response = client.post("/api/chat", json={
            "conversation_id": created.json()["id"],
            "message": "Hello",
            "approve_external": False,
        })
        self.assertEqual(response.status_code, 403)
        self.assertIn("Approval is required", response.json()["detail"])

    def test_approved_request_without_key_fails_safely(self):
        created = client.post("/api/conversations", json={"title": "Missing key"})
        response = client.post("/api/chat", json={
            "conversation_id": created.json()["id"],
            "message": "Hello",
            "approve_external": True,
        })
        self.assertEqual(response.status_code, 503)
        self.assertIn("OPENAI_API_KEY", response.json()["detail"])

    def test_unknown_conversation_is_not_found(self):
        response = client.get("/api/conversations/not-a-real-id/messages")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
