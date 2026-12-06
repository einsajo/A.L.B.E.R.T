import os,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
_tmp=tempfile.TemporaryDirectory();os.environ["ALBERT_DB_PATH"]=str(Path(_tmp.name)/"test.db");os.environ.pop("OPENAI_API_KEY",None)
from fastapi.testclient import TestClient
from backend.app import app
client=TestClient(app)
class MemoryKnowledgeTests(unittest.TestCase):
 def test_memory_crud_and_search(self):
  x=client.post("/api/memories",json={"category":"preference","content":"Prefer Malayalam and Manglish"});self.assertEqual(x.status_code,200);i=x.json()["id"]
  self.assertEqual(len(client.get("/api/search",params={"q":"Manglish"}).json()["memories"]),1)
  self.assertEqual(client.put("/api/memories/"+i,json={"category":"communication","content":"Simple Malayalam"}).status_code,200)
  self.assertEqual(client.delete("/api/memories/"+i).status_code,200)
 def test_knowledge_crud_and_search(self):
  x=client.post("/api/knowledge",json={"title":"Power supply notes","content":"Regulated supply maintains stable output voltage","source_name":"lab"});self.assertEqual(x.status_code,200);i=x.json()["id"]
  self.assertIn("stable output",client.get("/api/knowledge/"+i).json()["content"])
  self.assertEqual(len(client.get("/api/search",params={"q":"stable voltage"}).json()["documents"]),1)
  self.assertEqual(client.delete("/api/knowledge/"+i).status_code,200)
 def test_validation_and_missing(self):
  self.assertEqual(client.post("/api/memories",json={"category":"bad","content":"x"}).status_code,422)
  self.assertEqual(client.get("/api/knowledge/missing").status_code,404)
  self.assertEqual(client.delete("/api/memories/missing").status_code,404)
if __name__=="__main__":unittest.main()
