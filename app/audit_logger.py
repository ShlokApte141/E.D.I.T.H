import hashlib
import json
import os
import threading
from datetime import datetime, timezone
from app.config import AUDIT_LOG_PATH
from app.redactor import redact_preview

_write_lock = threading.Lock()


def write_audit_log(
    request_id: str,
    source: str,
    raw_content: str,
    decision: str,
    risk_score: float,
    reason_codes: list[str],
    model_used: str | None = None,
    latencies_ms: dict[str, float] | None = None,
) -> None:
    """Append one redacted JSONL entry safely. Raises on I/O failure so caller fails closed (503)."""
    log_dir = os.path.dirname(AUDIT_LOG_PATH)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id,
        "source": source,
        "decision": decision,
        "risk_score": risk_score,
        "reason_codes": reason_codes,
        "model_used": model_used,
        "latencies_ms": latencies_ms or {},
        "content_sha256": hashlib.sha256(raw_content.encode("utf-8")).hexdigest(),
        "preview": redact_preview(raw_content),
    }

    line = json.dumps(entry) + "\n"
    with _write_lock:
        with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line)