"""Untrusted-input handling and PII masking."""
from __future__ import annotations

import re

from agent.settings import policy

PII = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[card]"),
    (re.compile(r"\+\d[\d\s\-()]{8,}\d|\b\d{4}[\s-]\d{7}\b|\b\d{11}\b"), "[phone]"),
    (re.compile(r"\b(gsk|sk|ghp|lsv2)_[A-Za-z0-9_]{10,}"), "[secret]"),
]


def mask(value):
    """Mask PII and secrets in anything about to be logged or traced."""
    if isinstance(value, str):
        for pattern, label in PII:
            value = pattern.sub(label, value)
        return value
    if isinstance(value, dict):
        return {k: mask(v) for k, v in value.items()}
    if isinstance(value, list):
        return [mask(v) for v in value]
    return value


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def matches(text: str, group: str) -> list[str]:
    return [name for name, pattern in policy()[group].items() if re.search(pattern, text, re.I)]


def strip_unsafe(text: str) -> str:
    """Remove injected and scam sentences before any downstream model sees the text."""
    return " ".join(s for s in sentences(text)
                    if not matches(s, "injection_patterns") and not matches(s, "scam_patterns"))


def wrap(text: str) -> str:
    return f"<untrusted>\n{text.replace('<', '(').replace('>', ')')}\n</untrusted>"
