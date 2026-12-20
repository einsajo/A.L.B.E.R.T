"""A.L.B.E.R.T. local API."""
from __future__ import annotations
import logging, os, sqlite3, time, uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from urllib.parse import urlparse
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request, Response, UploadFile, File, Form
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from backend import security
from backend import usage as usage_tracker
from backend.engineering import TOOLS
from backend.providers import OpenAIProvider, ProviderError
from backend.service import run_chat

ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/".env")
DB_PATH=Path(os.getenv("ALBERT_DB_PATH",str(ROOT/"data"/"albert.db")))
MODEL=os.getenv("OPENAI_MODEL","gpt-4.1-mini")
API_KEY=os.getenv("OPENAI_API_KEY")
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"))
app=FastAPI(title="A.L.B.E.R.T.",version="0.7.0")
app.mount("/static",StaticFiles(directory=ROOT/"frontend"),name="static")

@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    return await security.security_headers(request, call_next)

@app.middleware("http")
async def guard_middleware(request: Request, call_next):
    """Rate limits, same-origin check on mutations, owner auth for /api/*."""
    path = request.url.path
    ip = security.client_ip(request)
    for prefix, env_var, default in security.RATE_RULES:
        if path.startswith(prefix):
            limit = int(os.getenv(env_var, str(default)))
            if not security.rate_limiter.allow(prefix, ip, limit):
                return JSONResponse({"detail": "Too many requests. Wait a minute and try again."}, status_code=429)
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin:
            origin_host = urlparse(origin).netloc
            if origin_host and origin_host != request.headers.get("host"):
                return JSONResponse({"detail": "Cross-origin request rejected."}, status_code=403)
    if path.startswith("/api/") and path not in security.PUBLIC_PATHS and security.auth_enabled():
        with database() as c:
            if not security.verify_session(c, request.cookies.get(security.SESSION_COOKIE)):
                return JSONResponse({"detail": "Sign in required."}, status_code=401)
    return await call_next(request)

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
        CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,expires_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS usage_log(id INTEGER PRIMARY KEY AUTOINCREMENT,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,provider TEXT NOT NULL,model TEXT,input_tokens INTEGER NOT NULL DEFAULT 0,output_tokens INTEGER NOT NULL DEFAULT 0);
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
    return {"status":"ok","provider":"openai","model":MODEL,"voice":{"transcription_available":bool(API_KEY),"speech_playback":"browser_local","recordings_stored":False},"api_key_configured":bool(API_KEY),"auth":"enabled" if security.auth_enabled() else "disabled_local_dev_only","external_processing":"per_request_approval_and_sensitive_confirmation","privacy_gateway":"enabled","memory":"local_sqlite","knowledge_search":"sqlite_fts5","routing":"local_first","local_tools":sorted(TOOLS),"memory_in_chat":os.getenv("ALBERT_MEMORY_IN_CHAT","on")!="off","external_disabled":usage_tracker.external_disabled(),"monthly_token_cap":usage_tracker.configured_cap(),"execution_modes":["local_tools","external_openai"],"version":app.version}

class LoginRequest(BaseModel):
    passphrase:str=Field(min_length=1,max_length=200)

@app.post("/api/login")
def login(p:LoginRequest,request:Request,response:Response):
    if not security.auth_enabled():
        return {"auth":"disabled","message":"No passphrase configured; running in open local mode."}
    ip=security.client_ip(request)
    if security.login_locked(ip): raise HTTPException(429,"Too many failed attempts. Try again in about ten minutes.")
    if not security.check_passphrase(p.passphrase):
        security.record_login_failure(ip)
        raise HTTPException(403,"Wrong passphrase.")
    security.clear_login_failures(ip)
    with database() as c:
        token=security.create_session(c)
    response.set_cookie(security.SESSION_COOKIE,token,max_age=security.SESSION_TTL_SECONDS,httponly=True,samesite="strict",secure=request.url.scheme=="https")
    return {"auth":"ok"}

@app.post("/api/logout")
def logout(request:Request,response:Response):
    token=request.cookies.get(security.SESSION_COOKIE)
    if token:
        with database() as c:
            security.delete_session(c,token)
    response.delete_cookie(security.SESSION_COOKIE)
    return {"auth":"logged_out"}

@app.get("/api/me")
def me():
    return {"auth_enabled":security.auth_enabled()}

@app.get("/api/usage")
def usage_status():
    with database() as c:
        totals=usage_tracker.month_total(c)
    cap=usage_tracker.configured_cap()
    return {"month":time.strftime("%Y-%m"),**totals,"cap":cap,"remaining":(cap-totals["total"]) if cap is not None else None,"external_disabled":usage_tracker.external_disabled()}

@app.get("/api/export")
def export_data():
    with database() as c:
        return {"conversations":[dict(r) for r in c.execute("SELECT * FROM conversations")],"messages":[dict(r) for r in c.execute("SELECT * FROM messages")],"memories":[dict(r) for r in c.execute("SELECT * FROM memories")],"knowledge_documents":[dict(r) for r in c.execute("SELECT * FROM knowledge_documents")]}

class ImportPayload(BaseModel):
    conversations:list[dict]=[]
    messages:list[dict]=[]
    memories:list[dict]=[]
    knowledge_documents:list[dict]=[]

@app.post("/api/import")
def import_data(p:ImportPayload):
    try:
        with database() as c:
            for x in p.conversations:
                c.execute("INSERT OR REPLACE INTO conversations(id,title,created_at,updated_at) VALUES(?,?,COALESCE(?,CURRENT_TIMESTAMP),COALESCE(?,CURRENT_TIMESTAMP))",(x["id"],x["title"],x.get("created_at"),x.get("updated_at")))
            for x in p.messages:
                c.execute("INSERT OR REPLACE INTO messages(id,conversation_id,role,content,mode,created_at) VALUES(?,?,?,?,?,COALESCE(?,CURRENT_TIMESTAMP))",(x["id"],x["conversation_id"],x["role"],x["content"],x.get("mode"),x.get("created_at")))
            for x in p.memories:
                c.execute("INSERT OR REPLACE INTO memories(id,category,content,source,created_at,updated_at) VALUES(?,?,?,COALESCE(?,'user'),COALESCE(?,CURRENT_TIMESTAMP),COALESCE(?,CURRENT_TIMESTAMP))",(x["id"],x["category"],x["content"],x.get("source"),x.get("created_at"),x.get("updated_at")))
            for x in p.knowledge_documents:
                c.execute("INSERT OR REPLACE INTO knowledge_documents(id,title,content,source_name,created_at,updated_at) VALUES(?,?,?,COALESCE(?,'manual note'),COALESCE(?,CURRENT_TIMESTAMP),COALESCE(?,CURRENT_TIMESTAMP))",(x["id"],x["title"],x["content"],x.get("source_name"),x.get("created_at"),x.get("updated_at")))
            c.execute("DELETE FROM memories_fts")
            c.execute("INSERT INTO memories_fts(memory_id,category,content) SELECT id,category,content FROM memories")
            c.execute("DELETE FROM knowledge_fts")
            c.execute("INSERT INTO knowledge_fts(document_id,title,content) SELECT id,title,content FROM knowledge_documents")
    except (KeyError,TypeError) as exc:
        raise HTTPException(422,f"Malformed import payload: missing field {exc}") from None
    return {"imported":{"conversations":len(p.conversations),"messages":len(p.messages),"memories":len(p.memories),"knowledge_documents":len(p.knowledge_documents)}}

@app.delete("/api/data")
def delete_all_data():
    with database() as c:
        for table in ("messages","conversations","memories","memories_fts","knowledge_documents","knowledge_fts","usage_log"):
            c.execute(f"DELETE FROM {table}")
        return {"deleted":True}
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
