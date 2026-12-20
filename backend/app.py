"""A.L.B.E.R.T. local API."""
from __future__ import annotations
import logging, os, sqlite3, uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, UploadFile, File, Form
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from backend.engineering import TOOLS
from backend.providers import OpenAIProvider, ProviderError
from backend.service import run_chat

ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/".env")
DB_PATH=Path(os.getenv("ALBERT_DB_PATH",str(ROOT/"data"/"albert.db")))
MODEL=os.getenv("OPENAI_MODEL","gpt-4.1-mini")
API_KEY=os.getenv("OPENAI_API_KEY")
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"))
app=FastAPI(title="A.L.B.E.R.T.",version="0.6.0")
app.mount("/static",StaticFiles(directory=ROOT/"frontend"),name="static")

@contextmanager
def database()->Iterator[sqlite3.Connection]:
    DB_PATH.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(DB_PATH); conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn; conn.commit()
    finally: conn.close()

def initialize_database():
    with database() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY,title TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT,conversation_id TEXT NOT NULL REFERENCES conversations(id),role TEXT NOT NULL CHECK(role IN ('user','assistant')),content TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id,id);
        CREATE TABLE IF NOT EXISTS memories(id TEXT PRIMARY KEY,category TEXT NOT NULL CHECK(category IN ('personal','project','preference','communication')),content TEXT NOT NULL,source TEXT NOT NULL DEFAULT 'user',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(memory_id UNINDEXED,category,content,tokenize='unicode61');
        CREATE TABLE IF NOT EXISTS knowledge_documents(id TEXT PRIMARY KEY,title TEXT NOT NULL,content TEXT NOT NULL,source_name TEXT NOT NULL DEFAULT 'manual note',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(document_id UNINDEXED,title,content,tokenize='unicode61');
        """)
        cols={r["name"] for r in c.execute("PRAGMA table_info(messages)")}
        if "mode" not in cols:
            c.execute("ALTER TABLE messages ADD COLUMN mode TEXT")
initialize_database()

class NewConversation(BaseModel):
    title:str=Field(default="New conversation",min_length=1,max_length=120)
class ChatRequest(BaseModel):
    conversation_id:str=Field(min_length=1,max_length=80)
    message:str=Field(min_length=1,max_length=12000)
    approve_external:bool=False
    approve_sensitive:bool=False
class MemoryInput(BaseModel):
    category:str=Field(pattern="^(personal|project|preference|communication)$")
    content:str=Field(min_length=1,max_length=4000)
class KnowledgeInput(BaseModel):
    title:str=Field(min_length=1,max_length=200)
    content:str=Field(min_length=1,max_length=50000)
    source_name:str=Field(default="manual note",max_length=200)

def exists(c,id):
    return c.execute("SELECT 1 FROM conversations WHERE id=?",(id,)).fetchone() is not None
def provider():
    return OpenAIProvider(api_key=API_KEY,model=MODEL) if API_KEY else None

@app.get("/")
def index(): return FileResponse(ROOT/"frontend"/"index.html")
@app.get("/api/health")
def health():
    return {"status":"ok","provider":"openai","model":MODEL,"voice":{"transcription_available":bool(API_KEY),"speech_playback":"browser_local","recordings_stored":False},"api_key_configured":bool(API_KEY),"external_processing":"per_request_approval_and_sensitive_confirmation","privacy_gateway":"enabled","memory":"local_sqlite","knowledge_search":"sqlite_fts5","routing":"local_first","local_tools":sorted(TOOLS),"memory_in_chat":os.getenv("ALBERT_MEMORY_IN_CHAT","on")!="off","execution_modes":["local_tools","external_openai"],"version":app.version}
@app.post("/api/voice/transcribe")
async def transcribe_voice(
    audio: UploadFile = File(...),
    consent_external_audio: bool = Form(False),
):
    """One-shot transcription; only explicitly approved audio leaves the server."""
    if not consent_external_audio:
        raise HTTPException(403, "Explicit approval is required before sending audio to OpenAI.")
    content_type = (audio.content_type or "").lower()
    if not content_type.startswith("audio/"):
        raise HTTPException(415, "Upload an audio recording.")
    if not API_KEY:
        raise HTTPException(503, "No external speech provider is configured. You can type your message instead.")
    payload = await audio.read(10 * 1024 * 1024 + 1)
    if not payload:
        raise HTTPException(400, "The recording is empty.")
    if len(payload) > 10 * 1024 * 1024:
        raise HTTPException(413, "Recording is too large. Keep it under 10 MB.")
    try:
        transcript = provider().transcribe(payload, audio.filename or "recording.webm", content_type)
    except ProviderError as exc:
        raise HTTPException(502, str(exc)) from None
    finally:
        await audio.close()
    return {"transcript": transcript, "provider": "openai", "recording_stored": False}


@app.get("/api/conversations")
def conversations():
    with database() as c: return [dict(x) for x in c.execute("SELECT id,title,created_at,updated_at FROM conversations ORDER BY updated_at DESC,rowid DESC")]
@app.post("/api/conversations")
def new_conversation(p:NewConversation):
    id=str(uuid.uuid4())
    with database() as c:
        c.execute("INSERT INTO conversations(id,title) VALUES(?,?)",(id,p.title.strip() or "New conversation"))
        return dict(c.execute("SELECT * FROM conversations WHERE id=?",(id,)).fetchone())
@app.get("/api/conversations/{id}/messages")
def messages(id:str):
    with database() as c:
        if not exists(c,id): raise HTTPException(404,"Conversation not found")
        return [dict(x) for x in c.execute("SELECT id,role,content,mode,created_at FROM messages WHERE conversation_id=? ORDER BY id",(id,))]
@app.post("/api/chat")
def chat(p:ChatRequest):
    with database() as c:
        return run_chat(c,p.conversation_id,p.message,p.approve_external,p.approve_sensitive,provider(),app.version)

class EngineeringRequest(BaseModel):
    tool:str=Field(min_length=1,max_length=60)
    inputs:dict=Field(default_factory=dict)

@app.post("/api/engineering")
def engineering_calculate(p:EngineeringRequest):
    fn=TOOLS.get(p.tool)
    if fn is None: raise HTTPException(404,f"Unknown tool. Available: {', '.join(sorted(TOOLS))}")
    try:
        return fn(**p.inputs)
    except TypeError:
        raise HTTPException(422,f"Invalid inputs for {p.tool}. Check the required fields.") from None
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from None

@app.get("/api/memories")
def memories():
    with database() as c: return [dict(x) for x in c.execute("SELECT * FROM memories ORDER BY updated_at DESC")]
@app.post("/api/memories")
def add_memory(p:MemoryInput):
    id=str(uuid.uuid4()); content=p.content.strip()
    with database() as c:
        c.execute("INSERT INTO memories(id,category,content) VALUES(?,?,?)",(id,p.category,content))
        c.execute("INSERT INTO memories_fts VALUES(?,?,?)",(id,p.category,content))
        return dict(c.execute("SELECT * FROM memories WHERE id=?",(id,)).fetchone())
@app.put("/api/memories/{id}")
def edit_memory(id:str,p:MemoryInput):
    with database() as c:
        if not c.execute("SELECT 1 FROM memories WHERE id=?",(id,)).fetchone(): raise HTTPException(404,"Memory not found")
        c.execute("UPDATE memories SET category=?,content=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(p.category,p.content.strip(),id))
        c.execute("DELETE FROM memories_fts WHERE memory_id=?",(id,))
        c.execute("INSERT INTO memories_fts VALUES(?,?,?)",(id,p.category,p.content.strip()))
        return dict(c.execute("SELECT * FROM memories WHERE id=?",(id,)).fetchone())
@app.delete("/api/memories/{id}")
def remove_memory(id:str):
    with database() as c:
        c.execute("DELETE FROM memories_fts WHERE memory_id=?",(id,))
        if not c.execute("DELETE FROM memories WHERE id=?",(id,)).rowcount: raise HTTPException(404,"Memory not found")
        return {"deleted":True,"id":id}

@app.get("/api/knowledge")
def knowledge():
    with database() as c: return [dict(x) for x in c.execute("SELECT id,title,source_name,created_at,updated_at,length(content) content_length FROM knowledge_documents ORDER BY updated_at DESC")]
@app.post("/api/knowledge")
def add_knowledge(p:KnowledgeInput):
    id=str(uuid.uuid4()); title=p.title.strip(); content=p.content.strip()
    with database() as c:
        c.execute("INSERT INTO knowledge_documents(id,title,content,source_name) VALUES(?,?,?,?)",(id,title,content,p.source_name.strip() or "manual note"))
        c.execute("INSERT INTO knowledge_fts VALUES(?,?,?)",(id,title,content))
        return dict(c.execute("SELECT id,title,source_name,created_at,updated_at,length(content) content_length FROM knowledge_documents WHERE id=?",(id,)).fetchone())
@app.get("/api/knowledge/{id}")
def read_knowledge(id:str):
    with database() as c:
        row=c.execute("SELECT * FROM knowledge_documents WHERE id=?",(id,)).fetchone()
        if not row: raise HTTPException(404,"Knowledge document not found")
        return dict(row)
@app.delete("/api/knowledge/{id}")
def remove_knowledge(id:str):
    with database() as c:
        c.execute("DELETE FROM knowledge_fts WHERE document_id=?",(id,))
        if not c.execute("DELETE FROM knowledge_documents WHERE id=?",(id,)).rowcount: raise HTTPException(404,"Knowledge document not found")
        return {"deleted":True,"id":id}
@app.get("/api/search")
def search(q:str=Query(min_length=2,max_length=200)):
    terms=[x.replace('"','""') for x in q.strip().split() if x]
    if not terms: raise HTTPException(400,"Enter a search term")
    match=" AND ".join('"'+x+'"' for x in terms)
    with database() as c:
        ms=c.execute("SELECT m.id,m.category,m.content,m.updated_at FROM memories_fts f JOIN memories m ON m.id=f.memory_id WHERE memories_fts MATCH ? LIMIT 20",(match,)).fetchall()
        ds=c.execute("SELECT d.id,d.title,d.source_name,snippet(knowledge_fts,2,'[',']','…',18) excerpt FROM knowledge_fts JOIN knowledge_documents d ON d.id=knowledge_fts.document_id WHERE knowledge_fts MATCH ? LIMIT 20",(match,)).fetchall()
        return {"query":q,"memories":[dict(x) for x in ms],"documents":[dict(x) for x in ds]}
