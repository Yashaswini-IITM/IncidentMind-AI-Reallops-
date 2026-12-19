"""Redact secrets and personal data before any text is embedded or sent to an AI provider."""
import re

_RULES = [
    (re.compile(r"(?i)\bbearer\s+[a-z0-9._\-]{8,}"), "Bearer [REDACTED_TOKEN]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"), "[REDACTED_KEY]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"), "[REDACTED_JWT]"),
    (re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|token|authorization)\b(\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|\S+)"), r"\1\2[REDACTED]"),
    (re.compile(r"(?i)([a-z][a-z0-9+.\-]*://[^\s:/@]+:)[^\s@]+@"), r"\1[REDACTED]@"),
    (re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_ID]"),
    (re.compile(r"\b\d{4}[ -]\d{4}[ -]\d{4}[ -]\d{1,4}\b|\b\d{16}\b"), "[REDACTED_NUMBER]"),
]


def redact(text):
    text = text or ""
    for rx, repl in _RULES:
        text = rx.sub(repl, text)
    return text
