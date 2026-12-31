import re

REDACT_PATTERNS = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL]"),
    (
        re.compile(
            r"\b(sk-|pk-|ghp_|AIza|api[_-]?key[=:\s]+)[A-Za-z0-9\-_]{12,}\b",
            re.IGNORECASE,
        ),
        "[SECRET]",
    ),
    (re.compile(r"\b\d{3}[-.\s]?\d{2}[-.\s]?\d{4}\b"), "[SSN]"),
]


def redact_text(text: str) -> tuple[str, bool]:
    """Redact common PII/secrets. Returns (redacted_text, was_modified)."""
    redacted = text
    for pattern, replacement in REDACT_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted, (redacted != text)


def redact_preview(text: str, max_len: int = 120) -> str:
    """Redact PII/secrets and truncate for safe audit logging."""
    redacted, _ = redact_text(text)
    if len(redacted) > max_len:
        return redacted[:max_len] + "..."
    return redacted