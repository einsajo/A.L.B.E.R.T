import os,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
_tmp=tempfile.TemporaryDirectory()
os.environ["ALBERT_DB_PATH"]=str(Path(_tmp.name)/"test.db")
os.environ.pop("OPENAI_API_KEY",None)
from fastapi.testclient import TestClient
from backend.app import app
client=TestClient(app)
class ApiTests(unittest.TestCase):
 def test_health_without_key(self):
  r=client.get("/api/health");self.assertEqual(r.status_code,200);self.assertFalse(r.json()["api_key_configured"])
 def test_create_and_list(self):
  x=client.post("/api/conversations",json={"title":"Test"});self.assertEqual(x.status_code,200)
  self.assertTrue(any(y["id"]==x.json()["id"] for y in client.get("/api/conversations").json()))
 def test_requires_external_approval(self):
  x=client.post("/api/conversations",json={});r=client.post("/api/chat",json={"conversation_id":x.json()["id"],"message":"Hi","approve_external":False})
  self.assertEqual(r.status_code,403)
 def test_missing_key_fails_closed(self):
  x=client.post("/api/conversations",json={});r=client.post("/api/chat",json={"conversation_id":x.json()["id"],"message":"Hi","approve_external":True})
  self.assertEqual(r.status_code,503)
 def test_unknown_conversation(self):
  self.assertEqual(client.get("/api/conversations/nope/messages").status_code,404)
if __name__=="__main__":unittest.main()
