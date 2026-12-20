"""External-provider usage accounting and budget enforcement.

Records token counts per external call (never prompts or content) and can
fail closed when a monthly cap or the owner kill switch is set.
"""
from __future__ import annotations

import os
import sqlite3


def month_total(conn: sqlite3.Connection) -> dict:
    row = conn.execute(
        "SELECT COALESCE(SUM(input_tokens),0) i, COALESCE(SUM(output_tokens),0) o "
        "FROM usage_log WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now')"
    ).fetchone()
    return {"input_tokens": row["i"], "output_tokens": row["o"], "total": row["i"] + row["o"]}


def configured_cap() -> int | None:
    raw = os.getenv("ALBERT_MONTHLY_TOKEN_CAP", "").strip()
    if not raw:
        return None
    try:
        cap = int(raw)
    except ValueError:
        return None
    return cap if cap > 0 else None


def budget_exceeded(conn: sqlite3.Connection) -> bool:
    cap = configured_cap()
    return cap is not None and month_total(conn)["total"] >= cap


def record(conn: sqlite3.Connection, provider_name: str, model: str | None,
           usage: dict | None) -> None:
    usage = usage or {}
    conn.execute(
        "INSERT INTO usage_log(provider, model, input_tokens, output_tokens) VALUES (?,?,?,?)",
        (provider_name, model or "unknown",
         int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0)),
    )


def external_disabled() -> bool:
    return os.getenv("ALBERT_EXTERNAL_DISABLED", "") == "1"
