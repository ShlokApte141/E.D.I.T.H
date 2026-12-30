from typing import Literal
from pydantic import BaseModel, Field

SourceType = Literal["user_prompt", "rag_context", "tool_output"]
DecisionType = Literal["ALLOW", "ESCALATE", "BLOCK"]


class InspectRequest(BaseModel):
    source: SourceType
    content: str = Field(..., min_length=1, max_length=10000)


class InspectResponse(BaseModel):
    request_id: str
    decision: DecisionType
    risk_score: float = Field(..., ge=0.0, le=1.0)
    reason_codes: list[str]
    safe_response: str
    model_used: str | None = None