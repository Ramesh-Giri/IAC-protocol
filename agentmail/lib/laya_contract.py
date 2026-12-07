"""Share tier/privacy rules between research exports and launch-time inference.

Reads tracked tier definitions and optional ignored site identity patterns.
Sanitizers preserve paragraphs, redact private values and apply a shared bounded
head/tail excerpt. No model calls, network or file writes occur here.
"""
from __future__ import annotations

import re
import os
from pathlib import Path

MAX_BRIEF_CHARS = 4000
CONTRACT_PATH = Path(__file__).resolve().parents[1] / "research" / "layaroute" / "TIERS.md"


def _load_tiers() -> dict[str, str]:
    text = CONTRACT_PATH.read_text(encoding="utf-8")
    pairs = re.findall(r"^\d+\. \*\*([^*]+)\*\* — (.+)$", text, re.MULTILINE)
    tiers = {name: definition.strip() for name, definition in pairs}
    expected = {"security-critical", "strong", "host-tools", "mechanical", "routine"}
    if set(tiers) != expected:
        raise RuntimeError(f"invalid Laya tier contract at {CONTRACT_PATH}")
    return tiers


TIERS = _load_tiers()
_SECRET_PATTERNS = (
    (re.compile(r"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S), "[redacted key]"),
    (re.compile(r"(?i)\bBearer\s+\S+"), "Bearer [redacted]"),
    (re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{20,}|gh[pousr]_[A-Za-z0-9_]{20,})\b"), "[redacted token]"),
    (re.compile(r"(?i)(?<![\w.])0\.0\.\d+(?:\+\d+)?\b"), "[redacted account id]"),
    (re.compile(r"(?i)\b(?:0x[a-f0-9]{16,}|(?:acct|cus|sub|pi|pm|ch)_[A-Za-z0-9]{8,})\b"), "[redacted account id]"),
    (re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I), "[redacted email]"),
    (re.compile(r"https?://[^\s)\]>]+", re.I), "[redacted URL]"),
    (re.compile(r"(?<!\w)@[A-Za-z0-9_.-]{2,}"), "[redacted handle]"),
    (re.compile(r"\b[A-Z][A-Za-z0-9_.-]*(?:GmbH|LLC|Inc|Ltd|Corporation|Org)/[A-Za-z0-9_.-]+\b"), "[redacted repository handle]"),
    (re.compile(r"\b[A-Z][A-Za-z0-9.-]*(?:GmbH|LLC|Inc|Ltd|Corporation|Org)\b"), "[redacted organization]"),
    (re.compile(r"/(?:Users|home)/[^\s,;:)]+"), "[local path]"),
    (re.compile(r"\b[0-9a-f]{40,64}\b", re.I), "[redacted identifier]"),
    (re.compile(r"(?<!\w)\+?\d(?:[ ().-]*\d){8,}(?!\w)"), "[redacted number]"),
    # Catch remaining capitalized human names in the common attribution forms.
    (re.compile(r"\b(?i:by|from|owner|author|reviewer|requested by)\s+([A-Z][a-z]{2,}\s+[A-Z][a-z]{2,})\b"), r"[attribution] [person]"),
)


def sanitize_full_text(value: str) -> str:
    """Apply the common privacy scrub without truncating the brief."""
    text = str(value or "")
    for pattern, replacement in _SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    # Private site identities are overlay data rather than public code literals.
    data = Path(os.environ.get("LAYA_DATA_DIR") or Path(__file__).resolve().parents[2] / "local/laya")
    private_terms = Path(os.environ.get("LAYA_PRIVACY_TERMS") or data / "privacy-terms.txt")
    if private_terms.exists():
        for term in private_terms.read_text().splitlines():
            if term.strip() and not term.startswith("#"):
                text = re.sub(term.strip(), "[person]", text, flags=re.I)
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def truncate_text(text: str, limit: int = MAX_BRIEF_CHARS) -> str:
    """Keep a complete lead and tail when applying the shared length bound."""
    if len(text) <= limit:
        return text
    head_budget = min(2800, max(1, limit - 8))
    tail_budget = max(0, limit - head_budget - 5)
    head, tail = text[:head_budget], text[-tail_budget:] if tail_budget else ""
    if " " in head:
        head = head.rsplit(" ", 1)[0]
    if " " in tail:
        tail = tail.split(" ", 1)[1]
    return (head.rstrip(" ,;:-") + " […] " + tail.lstrip(" ,;:-"))[:limit]


def sanitize_text(value: str, limit: int = MAX_BRIEF_CHARS) -> str:
    """Apply the common privacy scrub and the same bounded excerpt policy."""
    return truncate_text(sanitize_full_text(value), limit)
