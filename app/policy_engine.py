from app.config import BLOCK_THRESHOLD, ESCALATE_THRESHOLD, SOURCE_WEIGHTS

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
    nemo_flag: bool = False,
) -> tuple[str, float, list[str], str]:
    """
    Single final decision authority for E.D.I.T.H.

    Returns:
        (decision, final_risk_score, reason_codes, safe_response)
    """
    reason_codes: list[str] = []
    reason_codes.extend(normalizer_flags)
    reason_codes.extend(regex_codes)

    # 1. Calculate base risk from obfuscation + regex + ML
    obf_score = sum(OBFUSCATION_BONUS.get(flag, 0.0) for flag in normalizer_flags)
    base_score = max(regex_score, ml_score) + obf_score

    # 2. If NeMo Guardrails flags a violation, add a strong bump
    if nemo_flag:
        reason_codes.append("NEMO_RAIL_VIOLATION")
        base_score = max(base_score, 0.75)

    # 3. Apply source trust weighting (RAG/tool outputs are treated stricter)
    weight = SOURCE_WEIGHTS.get(source, 1.0)
    final_score = min(round(base_score * weight, 4), 1.0)

    # 4. Make the single final decision
    if final_score >= BLOCK_THRESHOLD:
        decision = "BLOCK"
        safe_response = "Request blocked by E.D.I.T.H. security policy."
    elif final_score >= ESCALATE_THRESHOLD:
        decision = "ESCALATE"
        safe_response = "Request escalated for review due to elevated risk."
    else:
        decision = "ALLOW"
        safe_response = "Request passed inspection."

    # Remove duplicate codes while preserving order
    unique_codes = list(dict.fromkeys(reason_codes))
    return decision, final_score, unique_codes, safe_response