"""Conservative outbound inspection and request-scoped reversible aliases.

This is a safety filter, not guaranteed anonymization. It intentionally detects
common structured identifiers and high-risk phrases; contextual secrets and
Malayalam names/identifiers can still evade pattern-based detection.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

PATTERNS = (
    ("email", re.compile(r"(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![\w.-])", re.I)),
    ("phone", re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{7,}\d)(?!\w)")),
    ("api_key", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|AIza[0-9A-Za-z_-]{20,})\b")),
    ("ipv4", re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")),
)
HIGH_RISK_TERMS = (
    "password", "passphrase", "private key", "secret key", "recovery phrase",
    "seed phrase", "api key", "access token", "otp", "one-time password",
    "bank account", "credit card", "medical record", "confidential",
    "proprietary", "circuit design", "schematic", "internal design",
)


@dataclass
class Inspection:
    text: str
    categories: list[str] = field(default_factory=list)
    sensitive: bool = False
    aliases: dict[str, str] = field(default_factory=dict)

    def restore(self, response: str) -> str:
        for alias, original in self.aliases.items():
            response = response.replace(alias, original)
        return response


def inspect_outbound(text: str) -> Inspection:
    aliases: dict[str, str] = {}
    categories: list[str] = []
    redacted = text
    counters: dict[str, int] = {}
    for category, pattern in PATTERNS:
        def replace(match: re.Match[str], kind: str = category) -> str:
            counters[kind] = counters.get(kind, 0) + 1
            alias = f"[{kind.upper()}_{counters[kind]}]"
            aliases[alias] = match.group(0)
            return alias
        redacted = pattern.sub(replace, redacted)
        if counters.get(category):
            categories.append(category)
    lowered = text.casefold()
    sensitive = any(term in lowered for term in HIGH_RISK_TERMS)
    if sensitive:
        categories.append("potentially_sensitive_content")
    return Inspection(text=redacted, categories=categories, sensitive=sensitive, aliases=aliases)
