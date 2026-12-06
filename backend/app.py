"""A.L.B.E.R.T. API: local persistence and consent-gated provider orchestration."""
from __future__ import annotations

import logging
import os
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.providers import OpenAIProvider
from backend.service import run_chat

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DB_PATH = Path(os.getenv("ALBERT_DB_PATH", str(ROOT / "data" / "albert.db")))
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
API_KEY = os.getenv("OPENAI_API_KEY")
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("albert")

app = FastAPI(title="A.L.B.E.R.T.", version="0.2.0")
app.mount("/static", StaticFiles(directory=ROOT / "frontend"), name="static")


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def initialize_database() -> None:
    with database() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL REFERENCES conversations(id),
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_messages_conversation
                ON messages(conversation_id, id);
        """)


initialize_database()


class NewConversation(BaseModel):
    title: str = Field(default="New conversation", min_length=1, max_length=120)


class ChatRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=12000)
    approve_external: bool = False
    approve_sensitive: bool = False


def conversation_exists(conn: sqlite3.Connection, conversation_id: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM conversations WHERE id = ?", (conversation_id,)
    ).fetchone() is not None


def configured_provider():
    if not API_KEY:
        return None
    return OpenAIProvider(api_key=API_KEY, model=MODEL)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(ROOT / "frontend" / "index.html")


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "provider": "openai",
        "model": MODEL,
        "api_key_configured": bool(API_KEY),
        "external_processing": "per_request_approval_and_sensitive_confirmation",
        "privacy_gateway": "enabled",
        "version": app.version,
    }


@app.get("/api/conversations")
def list_conversations() -> list[dict]:
    with database() as conn:
        rows = conn.execute(
            "SELECT id, title, created_at, updated_at FROM conversations "
            "ORDER BY updated_at DESC, rowid DESC"
        ).fetchall()
        return [dict(row) for row in rows]


@app.post("/api/conversations")
def create_conversation(payload: NewConversation) -> dict:
    conversation_id = str(uuid.uuid4())
    with database() as conn:
        conn.execute(
            "INSERT INTO conversations(id, title) VALUES (?, ?)",
            (conversation_id, payload.title.strip() or "New conversation"),
        )
        row = conn.execute(
            "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
            (conversation_id,),
        ).fetchone()
        return dict(row)


@app.get("/api/conversations/{conversation_id}/messages")
def get_messages(conversation_id: str) -> list[dict]:
    with database() as conn:
        if not conversation_exists(conn, conversation_id):
            raise HTTPException(status_code=404, detail="Conversation not found")
        rows = conn.execute(
            "SELECT id, role, content, created_at FROM messages "
            "WHERE conversation_id = ? ORDER BY id",
            (conversation_id,),
        ).fetchall()
        return [dict(row) for row in rows]


@app.post("/api/chat")
def chat(payload: ChatRequest) -> dict:
    if not payload.approve_external:
        raise HTTPException(
            status_code=403,
            detail="Explicit approval is required for every external AI request.",
        )
    provider = configured_provider()
    if provider is None:
        raise HTTPException(
            status_code=503,
            detail="OpenAI is not configured. Add OPENAI_API_KEY to the server environment.",
        )
    with database() as conn:
        return run_chat(
            conn=conn,
            conversation_id=payload.conversation_id,
            message=payload.message,
            approve_external=payload.approve_external,
            approve_sensitive=payload.approve_sensitive,
            provider=provider,
        )
