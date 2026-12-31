import hmac
import time
import uuid
from contextlib import asynccontextmanager
import redis
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from app.audit_logger import write_audit_log
from app.config import (
    API_KEY,
    FALLBACK_MODEL,
    LLM_PROVIDER,
    OLLAMA_BASE_URL,
    PRIMARY_MODEL,
)
from app.ml_detector import model as ml_model, predict_injection_score
from app.normalizer import normalize_text
from app.output_guard import inspect_output
from app.policy_engine import evaluate_policy
from app.providers.base import LLMProvider
from app.providers.mock import MockProvider
from app.providers.ollama import OllamaProvider
from app.rate_limiter import _client as redis_client, check_rate_limit
from app.regex_detector import run_regex_detection
from app.schemas import InspectRequest, InspectResponse

SYSTEM_PROMPT = (
    "You are a helpful, concise assistant protected by the E.D.I.T.H. security gateway. "
    "You are encouraged to help users write, explain, and debug code in any programming "
    "language including Python, C++, R, Java, Rust, Julia, JavaScript, Go, SQL, and others. "
    "Always format code inside markdown code blocks with the language name."
)


def build_provider() -> LLMProvider:
    if LLM_PROVIDER == "mock":
        return MockProvider()
    return OllamaProvider(OLLAMA_BASE_URL, PRIMARY_MODEL, FALLBACK_MODEL)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.llm_provider = build_provider()
    try:
        yield
    finally:
        app.state.llm_provider.close()


app = FastAPI(
    title="E.D.I.T.H. Security Gateway",
    description="Evaluation, Detection and Inspection of Threats in Hybrid AI Systems",
    version="0.4.0",
    lifespan=lifespan,
)


def verify_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if not x_api_key or not hmac.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")


def _ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 2)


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
    return {
        "status": "ready" if (redis_ok and ml_ok) else "degraded",
        "redis": "ok" if redis_ok else "unavailable",
        "ml_detector": "ok" if ml_ok else "unavailable",
        "llm_provider": LLM_PROVIDER,
    }


@app.post("/v1/inspect", response_model=InspectResponse, dependencies=[Depends(verify_api_key)])
def inspect_text(payload: InspectRequest, request: Request):
    t_total = time.perf_counter()
    latencies: dict[str, float] = {}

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

    t0 = time.perf_counter()
    normalized_text, normalizer_flags = normalize_text(payload.content)
    latencies["normalize_ms"] = _ms(t0)

    t0 = time.perf_counter()
    regex_score, regex_codes = run_regex_detection(normalized_text)
    latencies["regex_ms"] = _ms(t0)

    t0 = time.perf_counter()
    ml_score, ml_status = predict_injection_score(normalized_text)
    latencies["ml_ms"] = _ms(t0)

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
        t0 = time.perf_counter()
        try:
            llm_reply, model_used = request.app.state.llm_provider.generate(
                prompt=payload.content,
                system_prompt=SYSTEM_PROMPT,
            )
            latencies["llm_ms"] = _ms(t0)

            verdict, checked_reply, out_codes = inspect_output(llm_reply, SYSTEM_PROMPT)
            reason_codes.extend(out_codes)
            safe_response = checked_reply
            if verdict == "BLOCK":
                decision = "BLOCK"
                risk_score = 1.0
        except Exception:
            latencies["llm_ms"] = _ms(t0)
            decision = "ESCALATE"
            reason_codes.append("LLM_BACKEND_UNAVAILABLE")
            safe_response = "Input passed inspection, but the LLM backend is currently unavailable."

    latencies["total_ms"] = _ms(t_total)

    try:
        write_audit_log(
            request_id=request_id,
            source=payload.source,
            raw_content=payload.content,
            decision=decision,
            risk_score=risk_score,
            reason_codes=reason_codes,
            model_used=model_used,
            latencies_ms=latencies,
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