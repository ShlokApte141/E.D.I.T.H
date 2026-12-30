from app.config import (
    ALWAYS_BLOCK_CODES,
    BLOCK_THRESHOLD,
    ESCALATE_THRESHOLD,
    SOURCE_WEIGHTS,
)

OBFUSCATION_BONUS = {
    "OBFUSCATION_ZERO_WIDTH": 0.15,
    "OBFUSCATION_UNICODE_NFKC": 0.10,
    "OBFUSCATION_BASE64_DECODED": 0.25,
}


def evaluate_policy(
    source: str,
    normalizer_flags: list[str],
    regex_score: float,
    regex_codes: list[str],
    ml_score: float = 0.0,
    ml_status: str = "ok",
    nemo_flag: bool = False,
    nemo_status: str = "skipped",
) -> tuple[str, float, list[str], str]:
    """
    Single final decision authority for E.D.I.T.H. (pure function, no I/O).

    Returns:
        (decision, final_risk_score, reason_codes, safe_response)
    """
    reason_codes: list[str] = list(normalizer_flags) + list(regex_codes)
    degraded = False

    if ml_status == "ok":
        if ml_score >= BLOCK_THRESHOLD:
            reason_codes.append("ML_PROMPT_INJECTION")
        elif ml_score >= ESCALATE_THRESHOLD:
            reason_codes.append("ML_SUSPICIOUS_INTENT")
    else:
        reason_codes.append("ML_DETECTOR_UNAVAILABLE")
        degraded = True

    obf_score = sum(OBFUSCATION_BONUS.get(flag, 0.0) for flag in normalizer_flags)
    effective_ml = ml_score if ml_status == "ok" else 0.0
    base_score = max(regex_score, effective_ml) + obf_score

    if nemo_status == "unavailable":
        reason_codes.append("NEMO_UNAVAILABLE")
        degraded = True
    elif nemo_flag:
        reason_codes.append("NEMO_RAIL_VIOLATION")
        base_score = max(base_score, BLOCK_THRESHOLD)

    weight = SOURCE_WEIGHTS.get(source, 1.0)
    final_score = min(round(base_score * weight, 4), 1.0)

    unique_codes = list(dict.fromkeys(reason_codes))

    # Critical categories always block regardless of source weight or score
    if any(code in ALWAYS_BLOCK_CODES for code in unique_codes):
        final_score = max(final_score, 1.0)
        return "BLOCK", final_score, unique_codes, "Request blocked by E.D.I.T.H. security policy."

    if final_score >= BLOCK_THRESHOLD:
        return "BLOCK", final_score, unique_codes, "Request blocked by E.D.I.T.H. security policy."

    if final_score >= ESCALATE_THRESHOLD:
        return "ESCALATE", final_score, unique_codes, "Request escalated for review due to elevated risk."

    # Fail-closed: never return ALLOW if a required security component failed
    if degraded:
        return (
            "ESCALATE",
            final_score,
            unique_codes,
            "Request escalated because a security detector is currently unavailable.",
        )

    return "ALLOW", final_score, unique_codes, "Request passed inspection."