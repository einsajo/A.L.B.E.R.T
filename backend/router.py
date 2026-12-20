"""Local-first routing: decide what can be answered on-device.

Deterministic queries (engineering calculations, local library search,
diagnostics) never leave the device and never need a provider or external
approval. Everything else is routed to the external path, which stays behind
the privacy gateway and per-request approval (specification sections 5, 6).
"""
from __future__ import annotations

import re
import sqlite3

from backend import engineering

PREFIX = r"(meg|[kMmuµnp])?"
NUM = r"(\d+(?:\.\d+)?)"
RE_V = re.compile(NUM + r"\s*" + PREFIX + r"\s*(?:v\b|volts?\b)", re.IGNORECASE)
RE_A = re.compile(NUM + r"\s*" + PREFIX + r"\s*(?:a(?!h)\b|amps?\b|milliamps?\b)", re.IGNORECASE)
RE_MA = re.compile(NUM + r"\s*ma(?!h)\b", re.IGNORECASE)
RE_MAH = re.compile(NUM + r"\s*mah\b", re.IGNORECASE)
RE_R = re.compile(NUM + r"\s*" + PREFIX + r"\s*(?:ohms?\b|Ω)", re.IGNORECASE)
RE_R_BARE = re.compile(NUM + r"\s*(k|meg|M)(?![a-zA-ZµΩ])")
RE_C = re.compile(NUM + r"\s*" + PREFIX + r"\s*(?:f\b|farads?\b)", re.IGNORECASE)
RE_W = re.compile(NUM + r"\s*" + PREFIX + r"\s*(?:w\b|watts?\b)", re.IGNORECASE)


def _values(pattern: re.Pattern[str], text: str) -> list[float]:
    out = []
    for m in pattern.finditer(text):
        try:
            out.append(engineering.parse_si_value(m.group(1) + (m.group(2) or "")))
        except ValueError:
            continue
    return out


def _resistances(text: str) -> list[float]:
    found = [(m.span(), engineering.parse_si_value(m.group(1) + (m.group(2) or "")))
             for m in RE_R.finditer(text)]
    covered = [span for span, _ in found]
    for m in RE_R_BARE.finditer(text):
        if not any(s <= m.start() < e for s, e in covered):
            try:
                found.append((m.span(), engineering.parse_si_value(m.group(1) + m.group(2))))
            except ValueError:
                continue
    return [v for _, v in sorted(found)]


def _fmt(value: float, unit: str) -> str:
    for factor, prefix in ((1e9, "G"), (1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"), (1e-12, "p")):
        if abs(value) >= factor or factor == 1e-12:
            scaled = value / factor
            return f"{scaled:g} {prefix}{unit}"
    return f"{value:g} {unit}"


def _fmt_outputs(outputs: dict) -> str:
    suffix_units = {"_v": "V", "_a": "A", "_ohm": "Ω", "_w": "W", "_f": "F",
                    "_s": "s", "_mah": "mAh", "_ma": "mA", "_hours": "h"}
    parts = []
    for key, value in outputs.items():
        unit = next((u for s, u in suffix_units.items() if key.endswith(s)), "")
        label = key.rsplit("_", 1)[0].replace("_", " ")
        if isinstance(value, (int, float)) and unit:
            parts.append(f"{label} = {_fmt(float(value), unit)}")
        else:
            parts.append(f"{label} = {value}")
    return "; ".join(parts)


def format_engineering(result: dict) -> str:
    lines = [f"Formula: {result['formula']}", f"Result: {_fmt_outputs(result['outputs'])}"]
    for assumption in result["assumptions"]:
        lines.append(f"Note: {assumption}")
    if result.get("safety"):
        lines.append(f"Safety: {result['safety']}")
    lines.append("Calculated locally on your server; nothing left this device.")
    return "\n".join(lines)


def _engineering_reply(text: str) -> str | None:
    lowered = text.casefold()
    volts, amps = _values(RE_V, text), _values(RE_A, text)
    milliamps, mah = _values(RE_MA, text), _values(RE_MAH, text)
    ohms, farads, watts = _resistances(text), _values(RE_C, text), _values(RE_W, text)
    currents = amps + [m / 1000.0 for m in milliamps]
    try:
        if re.search(r"\bled\b", lowered) and ("resistor" in lowered or volts or "current" in lowered):
            if not volts:
                return ("I can size the LED resistor, but I need the supply voltage "
                        "(for example, 'LED on 12V'). Optionally add forward voltage "
                        "and current, e.g. 'vf 3.2V 20mA'.")
            supply = max(volts)
            vf = min(volts) if len(volts) > 1 else 2.0
            current = currents[0] if currents else 0.020
            return format_engineering(engineering.led_resistor(supply, vf, current))
        if "divider" in lowered or "vout" in lowered:
            if not volts or len(ohms) < 2:
                return ("For a voltage divider I need Vin and both resistors, "
                        "e.g. 'divider 12V 10k 4.7k'. Remember Vout sags under load.")
            return format_engineering(engineering.voltage_divider(max(volts), ohms[0], ohms[1]))
        if re.search(r"\brc\b", lowered) or "time constant" in lowered:
            if not ohms or not farads:
                return ("For an RC time constant I need one resistance and one "
                        "capacitance, e.g. 'RC 10k 100uF'.")
            return format_engineering(engineering.rc_time_constant(ohms[0], farads[0]))
        if "battery" in lowered or "runtime" in lowered:
            if not mah or not currents:
                return ("For battery runtime I need capacity and load, "
                        "e.g. '2000mAh battery 500mA load'.")
            return format_engineering(engineering.battery_runtime(mah[0], currents[0] * 1000.0))
        if "capacitor" in lowered or "capacitance" in lowered:
            if "series" in lowered and len(farads) >= 2:
                return format_engineering(engineering.capacitors_series(farads))
            if "parallel" in lowered and len(farads) >= 2:
                return format_engineering(engineering.capacitors_parallel(farads))
        if "series" in lowered and len(ohms) >= 2:
            return format_engineering(engineering.series_resistance(ohms))
        if "parallel" in lowered and len(ohms) >= 2:
            return format_engineering(engineering.parallel_resistance(ohms))
        if "ohm" in lowered or "power" in lowered:
            known = {"voltage": volts[0] if volts else None,
                     "current": currents[0] if currents else None,
                     "resistance": ohms[0] if ohms else None,
                     "power": watts[0] if watts else None}
            if sum(v is not None for v in known.values()) >= 2:
                return format_engineering(engineering.ohms_law(**known))
    except ValueError as exc:
        return f"I could not complete that calculation: {exc}"
    return None


def fts_match(query: str, operator: str = "AND", min_term_length: int = 1) -> str:
    terms = [t.replace('"', '""') for t in query.strip().split()
             if len(t) >= min_term_length]
    return f" {operator} ".join(f'"{t}"' for t in terms)


def _search_reply(conn: sqlite3.Connection, text: str) -> str | None:
    lowered = text.casefold().strip()
    query = None
    for prefix in ("search for ", "search my ", "search ", "find ", "look up ", "lookup "):
        if lowered.startswith(prefix):
            query = text[len(prefix):].strip()
            break
    if query is None and any(p in lowered for p in ("my notes", "my library", "my memory", "my memories")):
        query = re.sub(r"\b(my|notes?|library|memory|memories|search|find|in|for|what|do|i|know|about)\b",
                       " ", lowered).strip()
        query = re.sub(r"\s+", " ", query)
    if not query or len(query) < 2:
        return None
    if lowered.startswith("search my "):
        query = re.sub(r"^(notes?|library|memory|memories)\s+(for\s+)?", "", query).strip() or query
    match = fts_match(query)
    memories = conn.execute(
        "SELECT m.category, m.content FROM memories_fts f JOIN memories m ON m.id=f.memory_id "
        "WHERE memories_fts MATCH ? LIMIT 5", (match,)).fetchall()
    docs = conn.execute(
        "SELECT d.title, snippet(knowledge_fts,2,'[',']','…',14) excerpt FROM knowledge_fts "
        "JOIN knowledge_documents d ON d.id=knowledge_fts.document_id "
        "WHERE knowledge_fts MATCH ? LIMIT 5", (match,)).fetchall()
    if not memories and not docs:
        return (f"No local matches for '{query}'. I searched only your local memory and "
                "knowledge library; nothing left this device.")
    lines = [f"Local results for '{query}':"]
    for row in memories:
        lines.append(f"- Memory ({row['category']}): {row['content']}")
    for row in docs:
        lines.append(f"- {row['title']}: {row['excerpt']}")
    lines.append("From your local library only; nothing was sent anywhere.")
    return "\n".join(lines)


def _diagnostics_reply(conn: sqlite3.Connection, provider_available: bool, version: str) -> str:
    counts = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
              for table in ("conversations", "messages", "memories", "knowledge_documents")}
    return (
        "Local diagnostics:\n"
        f"- Version: {version}\n"
        f"- Conversations: {counts['conversations']} · messages: {counts['messages']}\n"
        f"- Memories: {counts['memories']} · knowledge documents: {counts['knowledge_documents']}\n"
        f"- External provider configured: {'yes' if provider_available else 'no'}\n"
        "- Storage: local SQLite with FTS5. All of this stayed on your server."
    )


HELP_REPLY = (
    "Here is what I can do entirely on your server, with nothing sent out:\n"
    "- Engineering calculations: Ohm's law, voltage dividers, LED resistors, "
    "series/parallel resistors and capacitors, RC time constants, battery runtime. "
    "Example: 'LED on 12V, vf 2.1V, 10mA' or 'divider 12V 10k 4.7k'.\n"
    "- Search your local memory and knowledge library: 'search my notes for buck converter'.\n"
    "- Server diagnostics: 'server status'.\n"
    "For open-ended questions I need an external AI provider, which requires your "
    "per-request approval and passes through the privacy gateway first."
)


def try_local(conn: sqlite3.Connection, message: str, provider_available: bool,
              version: str) -> dict | None:
    """Return a local reply dict, or None when the message needs an external model."""
    lowered = message.casefold().strip()
    if lowered in ("help", "what can you do", "capabilities", "what can you do?"):
        reply = HELP_REPLY
    elif any(p in lowered for p in ("server status", "system status", "diagnostics", "status report")):
        reply = _diagnostics_reply(conn, provider_available, version)
    else:
        reply = _engineering_reply(message) or _search_reply(conn, message)
    if reply is None:
        return None
    return {"reply": reply, "execution": {"mode": "local_tools", "external": False}}
