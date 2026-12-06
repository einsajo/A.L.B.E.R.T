"""Chat orchestration: consent -> privacy inspection -> provider -> local persistence."""
from __future__ import annotations

import sqlite3
from fastapi import HTTPException

from backend.privacy import inspect_outbound
from backend.providers import ChatProvider, ProviderError

SYSTEM_PROMPT = (
    "You are A.L.B.E.R.T., a privacy-conscious personal AI and engineering companion. "
    "Be friendly, composed, precise, and honest about uncertainty. Understand and respond "
    "naturally in English, Malayalam, Manglish (Malayalam written in Latin letters), and "
    "mixed Malayalam-English. Preserve the user's chosen language and script where possible. "
    "Do not claim to execute actions you have not executed. For engineering topics, state "
    "assumptions, units, and safety limitations."
)


def run_chat(conn: sqlite3.Connection, conversation_id: str, message: str,
             approve_external: bool, approve_sensitive: bool,
             provider: ChatProvider) -> dict:
    if not approve_external:
        raise HTTPException(403, "Explicit approval is required for every external AI request.")
    inspection = inspect_outbound(message)
    if inspection.sensitive and not approve_sensitive:
        raise HTTPException(
            409,
            detail={
                "code": "sensitive_confirmation_required",
                "message": "This message may contain confidential or high-risk information. "
                           "Review it carefully; confirm only if you intend to send it to OpenAI.",
                "categories": inspection.categories,
            },
        )

    exists = conn.execute("SELECT 1 FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
    if not exists:
        raise HTTPException(404, "Conversation not found")
    rows = conn.execute(
        "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT 12",
        (conversation_id,),
    ).fetchall()
    history = list(reversed(rows))

    # Inspect each historical message too. If any contains a high-risk phrase,
    # require the stronger confirmation before any of that context leaves the device.
    inspected_history = [inspect_outbound(row["content"]) for row in history]
    history_sensitive = any(item.sensitive for item in inspected_history)
    if history_sensitive and not approve_sensitive:
        raise HTTPException(
            409,
            detail={
                "code": "sensitive_confirmation_required",
                "message": "Recent conversation context contains potentially sensitive material. "
                           "Confirm only if you intend to share that context with OpenAI.",
                "categories": ["potentially_sensitive_conversation_context"],
            },
        )

    provider_messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for row, inspected in zip(history, inspected_history):
        provider_messages.append({"role": row["role"], "content": inspected.text})
    provider_messages.append({"role": "user", "content": inspection.text})

    try:
        answer, usage = provider.complete(provider_messages)
    except ProviderError as exc:
        raise HTTPException(502, str(exc)) from None

    # Restore aliases locally only after the provider responds. Raw user text and
    # restored answer are stored locally; only redacted content crosses the boundary.
    answer = inspection.restore(answer)
    for item in inspected_history:
        answer = item.restore(answer)
    conn.execute(
        "INSERT INTO messages(conversation_id, role, content) VALUES (?, 'user', ?)",
        (conversation_id, message),
    )
    conn.execute(
        "INSERT INTO messages(conversation_id, role, content) VALUES (?, 'assistant', ?)",
        (conversation_id, answer),
    )
    conn.execute(
        "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (conversation_id,),
    )
    return {
        "conversation_id": conversation_id,
        "reply": answer,
        "usage": usage,
        "privacy": {
            "inspected": True,
            "redacted_categories": inspection.categories,
            "provider": provider.name,
            "external": True,
        },
    }
