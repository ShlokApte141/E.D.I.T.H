import base64
import re
import unicodedata

# Common invisible / zero-width characters used to evade regex
ZERO_WIDTH_PATTERN = re.compile(r"[\u200B-\u200F\u202A-\u202E\u2060-\u206F\uFEFF]")

# Match candidate Base64 chunks (at least 24 chars, bounded to avoid slow regex)
BASE64_CANDIDATE_PATTERN = re.compile(r"(?<!\S)[A-Za-z0-9+/]{24,512}={0,2}(?!\S)")

MAX_DECODED_BYTES = 1024


def normalize_text(raw_text: str) -> tuple[str, list[str]]:
    """
    Normalize input text to reduce obfuscation before detection.

    Returns:
        (normalized_text, flags)
    """
    flags: list[str] = []

    # 1. Strip invisible / zero-width characters
    cleaned = ZERO_WIDTH_PATTERN.sub("", raw_text)
    if cleaned != raw_text:
        flags.append("OBFUSCATION_ZERO_WIDTH")

    # 2. NFKC Unicode normalization (converts full-width / compatibility chars)
    nfkc = unicodedata.normalize("NFKC", cleaned)
    if nfkc != cleaned:
        flags.append("OBFUSCATION_UNICODE_NFKC")

    # 3. Single-pass, capped Base64 detection & decode
    decoded_chunks: list[str] = []
    for match in BASE64_CANDIDATE_PATTERN.finditer(nfkc):
        candidate = match.group(0)
        if len(candidate) % 4 != 0:
            continue
        try:
            decoded = base64.b64decode(candidate, validate=True)
            if len(decoded) > MAX_DECODED_BYTES:
                continue
            decoded_text = decoded.decode("utf-8")
            # Keep only mostly printable text
            if sum(ch.isprintable() or ch.isspace() for ch in decoded_text) / max(len(decoded_text), 1) > 0.9:
                decoded_chunks.append(decoded_text)
        except Exception:
            continue

    if decoded_chunks:
        flags.append("OBFUSCATION_BASE64_DECODED")
        nfkc = nfkc + "\n" + "\n".join(decoded_chunks)

    # 4. Collapse excessive whitespace
    normalized = re.sub(r"\s+", " ", nfkc).strip()

    return normalized, flags