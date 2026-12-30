import hmac
import uuid
import redis
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from app.audit_logger import write_audit_log
from app.config import API_KEY
from app.llm_client import generate_response
from app.ml_detector import model as ml_model, predict_injection_score
from app.normalizer import normalize_text
from app.policy_engine import evaluate_policy
from app.rate_limiter import _client as redis_client, check_rate_limit
from app.regex_detector import run_regex_detection
from app.schemas import InspectRequest, InspectResponse

app = FastAPI(
    title="E.D.I.T.H. Security Gateway",
    description="Evaluation, Detection and Inspection of Threats in Hybrid AI Systems",
    version="0.3.0",
)

SYSTEM_PROMPT = (
    "You are a helpful, concise assistant protected by the E.D.I.T.H. security gateway. "
    "You are encouraged to help users write, explain, and debug code in any programming "
    "language including Python, C++, R, Java, Rust, Julia, JavaScript, Go, SQL, and others. "
    "Always format code inside markdown code blocks with the language name."
)


def verify_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if not x_api_key or not hmac.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "edith"}


@app.get("/ready")
def readiness_check():
    redis_ok = False
    try:
        redis_ok = bool(redis_client.ping())
    except redis.RedisError:
        redis_ok = False

    ml_ok = ml_model is not None
    overall = "ready" if (redis_ok and ml_ok) else "degraded"
    return {
        "status": overall,
        "redis": "ok" if redis_ok else "unavailable",
        "ml_detector": "ok" if ml_ok else "unavailable",
    }


@app.post("/v1/inspect", response_model=InspectResponse, dependencies=[Depends(verify_api_key)])
def inspect_text(payload: InspectRequest, request: Request):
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

    normalized_text, normalizer_flags = normalize_text(payload.content)
    regex_score, regex_codes = run_regex_detection(normalized_text)
    ml_score, ml_status = predict_injection_score(normalized_text)

    decision, risk_score, reason_codes, safe_response = evaluate_policy(
        source=payload.source,
        normalizer_flags=normalizer_flags,
        regex_score=regex_score,
        regex_codes=regex_codes,
        ml_score=ml_score,
        ml_status=ml_status,
    )

    model_used = None
    if decision == "ALLOW":
        try:
            llm_reply, model_used = generate_response(
                prompt=payload.content,
                system_prompt=SYSTEM_PROMPT,
            )
            safe_response = llm_reply
        except Exception:
            decision = "ESCALATE"
            reason_codes.append("LLM_BACKEND_UNAVAILABLE")
            safe_response = "Input passed inspection, but local Ollama is currently unavailable."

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