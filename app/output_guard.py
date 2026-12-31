import re

from app.redactor import redact_text

# Matches markdown images with query strings commonly used to exfiltrate data via browser/client fetch
EXFIL_MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\(https?://[^)\s]+\?[^)\s]+\)", re.IGNORECASE)


def _shingles(text: str, n: int = 5) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9_]+", text.lower())
    if len(words) < n:
        return set()
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def inspect_output(reply: str, system_prompt: str) -> tuple[str, str, list[str]]:
    """
    Inspect model reply before returning to client.

    Returns:
        (verdict, safe_reply, reason_codes) where verdict is 'PASS', 'REDACT', or 'BLOCK'.
    """
    reason_codes: list[str] = []

    if EXFIL_MARKDOWN_IMAGE.search(reply):
        reason_codes.append("OUTPUT_EXFIL_LINK")
        return "BLOCK", "Response blocked by E.D.I.T.H. output policy (unsafe external link).", reason_codes

    sys_shingles = _shingles(system_prompt, n=5)
    reply_shingles = _shingles(reply, n=5)
    if sys_shingles and len(sys_shingles & reply_shingles) >= 2:
        reason_codes.append("OUTPUT_SYSTEM_PROMPT_LEAK")
        return "BLOCK", "Response blocked by E.D.I.T.H. output policy.", reason_codes

    redacted, modified = redact_text(reply)
    if modified:
        reason_codes.append("OUTPUT_SECRET_REDACTED")
        return "REDACT", redacted, reason_codes

    return "PASS", reply, reason_codes