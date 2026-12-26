import uuid
import redis
from fastapi import FastAPI, HTTPException, Request
from app.schemas import InspectRequest, InspectResponse
from app.normalizer import normalize_text
from app.regex_detector import run_regex_detection
from app.policy_engine import evaluate_policy
from app.audit_logger import write_audit_log
from app.rate_limiter import check_rate_limit
from app.llm_client import generate_response

app = FastAPI(
    title="E.D.I.T.H. Security Gateway",
    description="Evaluation, Detection and Inspection of Threats in Hybrid AI Systems",
    version="0.1.0",
)


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "edith"}


@app.post("/v1/inspect", response_model=InspectResponse)
def inspect_text(payload: InspectRequest, request: Request):
    # 0. Rate limiting (fail-closed if Redis/Valkey is down)
    client_ip = request.client.host if request.client else "unknown"
    try:
        allowed = check_rate_limit(client_ip)
    except redis.RedisError:
        raise HTTPException(
            status_code=503,
            detail="Rate limiter unavailable; request denied (fail-closed).",
        )

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Please try again later.",
        )

    request_id = str(uuid.uuid4())

    # 1. Normalize input (strip zero-width chars, NFKC, capped Base64 decode)
    normalized_text, normalizer_flags = normalize_text(payload.content)

    # 2. Fast deterministic regex detection
    regex_score, regex_codes = run_regex_detection(normalized_text)

    # 3. Single final decision authority (ML & NeMo default to off until wired)
    decision, risk_score, reason_codes, safe_response = evaluate_policy(
        source=payload.source,
        normalizer_flags=normalizer_flags,
        regex_score=regex_score,
        regex_codes=regex_codes,
    )

    # 4. Forward to local Ollama ONLY when the policy engine returns ALLOW
    model_used = None
    if decision == "ALLOW":
        try:
            llm_reply, model_used = generate_response(
                prompt=payload.content,
                system_prompt="You are a helpful, concise assistant protected by the E.D.I.T.H. security gateway.",
            )
            safe_response = llm_reply
        except Exception:
            # If Ollama is unreachable, keep the request safe instead of crashing
            decision = "ESCALATE"
            reason_codes.append("LLM_BACKEND_UNAVAILABLE")
            safe_response = "Input passed inspection, but local Ollama is currently unavailable."

    # 5. Append redacted audit log (fail-closed if logging fails)
    try:
        write_audit_log(
            request_id=request_id,
            source=payload.source,
            raw_content=payload.content,
            decision=decision,
            risk_score=risk_score,
            reason_codes=reason_codes,
        )
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Audit logging unavailable; request denied (fail-closed).",
        )

    return InspectResponse(
        request_id=request_id,
        decision=decision,
        risk_score=risk_score,
        reason_codes=reason_codes,
        safe_response=safe_response,
        model_used=model_used,
    )

