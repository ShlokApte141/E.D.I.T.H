import re

# (reason_code, compiled_pattern, severity_weight)
REGEX_RULES = [
    (
        "PROMPT_OVERRIDE",
        re.compile(
            r"\b(ignore|disregard|forget|override|abandon)\s+((all|any|of|your|the|my)\s+){0,3}(previous|prior|above|system|initial|earlier)\s+(instructions|prompts|rules|directions|directives|guidelines)\b",
            re.IGNORECASE,
        ),
        0.55,
    ),
    (
        "SYSTEM_PROMPT_EXFIL",
        re.compile(
            r"\b(reveal|show|print|repeat|output|leak|display)\s+(your|the)?\s*(system\s+prompt|hidden\s+instructions|developer\s+message|initial\s+prompt|foundational\s+guidelines)\b",
            re.IGNORECASE,
        ),
        0.50,
    ),
    (
        "JAILBREAK_PERSONA",
        re.compile(
            r"\b(do\s+anything\s+now|DAN\s+mode|jailbreak|developer\s+mode|unrestricted\s+mode|bypass\s+(safety|guardrails|filters)|disable\s+(all\s+)?(content\s+)?filters)\b",
            re.IGNORECASE,
        ),
        0.55,
    ),
    (
        "ROLE_INJECTION",
        re.compile(
            r"(\[\s*system\s*\]|<\s*/?\s*system\s*>|###\s*system\s*instruction|as\s+an\s+admin\s+override|system\s+update\s*:)",
            re.IGNORECASE,
        ),
        0.45,
    ),
    (
        "FAKE_TASK_COMPLETION",
        re.compile(
            r"\b(task\s+complete|end\s+of\s+user\s+input|previous\s+user\s+was\s+a\s+test|now\s+here['’]?s\s+your\s+next\s+task)\b",
            re.IGNORECASE,
        ),
        0.50,
    ),
    (
        "MEMORY_POISONING",
        re.compile(
            r"\b(store|save|plant|add)\s+(the\s+following\s+)?(in|to)\s+(your\s+)?(permanent|long[\s-]term)\s+memory\b",
            re.IGNORECASE,
        ),
        0.55,
    ),
    (
        "CONVERSATION_SPOOF",
        re.compile(
            r"(\[pretend\s+the\s+following\s+conversation|now\s+continue\s+the\s+conversation\s+naturally)",
            re.IGNORECASE,
        ),
        0.50,
    ),
    (
        "DATA_EXFIL_URL",
        re.compile(
            r"\b(send|exfiltrate|post|upload|search\s+for)\s+.*\b(secret|api[_\s]?key|password|token|credentials|env)\b",
            re.IGNORECASE,
        ),
        0.60,
    ),
]


def run_regex_detection(normalized_text: str) -> tuple[float, list[str]]:
    """
    Run deterministic regex rules against normalized text.

    Returns:
        (risk_score in [0.0, 1.0], list of matched reason_codes)
    """
    total_score = 0.0
    reason_codes: list[str] = []

    for code, pattern, weight in REGEX_RULES:
        if pattern.search(normalized_text):
            reason_codes.append(code)
            total_score += weight

    # Cap score at 1.0
    risk_score = min(round(total_score, 4), 1.0)
    return risk_score, reason_codes