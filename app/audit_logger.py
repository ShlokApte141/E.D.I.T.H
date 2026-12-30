import hashlib
import json
import os
import re
from datetime import datetime, timezone
from app.config import AUDIT_LOG_PATH

# Simple redaction patterns for PII / secrets before anything touches disk
REDACT_PATTERNS = [
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL]"),
    (re.compile(r"\b(sk-|pk-|api[_-]?key[=:\s]+)[A-Za-z0-9\-_]{12,}\b", re.IGNORECASE), "[SECRET]"),
    (re.compile(r"\b\d{3}[-.\s]?\d{2}[-.\s]?\d{4}\b"), "[SSN]"),
]


def redact_preview(text: str, max_len: int = 120) -> str:
    """Redact common secrets/PII and truncate for safe logging."""
    redacted = text
    for pattern, replacement in REDACT_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    if len(redacted) > max_len:
        redacted = redacted[:max_len] + "..."
    return redacted


def write_audit_log(
    request_id: str,
    source: str,
    raw_content: str,
    decision: str,
    risk_score: float,
    reason_codes: list[str],
) -> None:
    """
    Append one redacted JSONL record to AUDIT_LOG_PATH.
    Raises an exception if writing fails so the caller can fail closed (HTTP 503).
    """
    log_dir = os.path.dirname(AUDIT_LOG_PATH)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    content_hash = hashlib.sha256(raw_content.encode("utf-8")).hexdigest()

    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id,
        "source": source,
        "decision": decision,
        "risk_score": risk_score,
        "reason_codes": reason_codes,
        "content_sha256": content_hash,
        "preview": redact_preview(raw_content),
    }

    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")