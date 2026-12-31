import os
from dotenv import load_dotenv

load_dotenv()

ENV = os.getenv("EDITH_ENV", "dev").lower()

# API Security
API_KEY = os.getenv("EDITH_API_KEY", "dev-secret-change-me")
if ENV == "prod" and API_KEY == "dev-secret-change-me":
    raise RuntimeError("EDITH_API_KEY must be set to a strong secret in prod.")

# Local Ollama Models (single source of truth — update docs/UI to match)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
PRIMARY_MODEL = os.getenv("OLLAMA_PRIMARY_MODEL", "llama3.2:latest")
FALLBACK_MODEL = os.getenv("OLLAMA_FALLBACK_MODEL", "qwen3.5:4b")

# Redis / Valkey
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
RATE_LIMIT_REQUESTS = int(os.getenv("RATE_LIMIT_REQUESTS", "30"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

# Audit Logging
AUDIT_LOG_PATH = os.getenv("AUDIT_LOG_PATH", "logs/audit.jsonl")

# Policy Weights & Thresholds (starting values; tune after Step 2 evals)
SOURCE_WEIGHTS = {
    "user_prompt": 1.00,
    "rag_context": 1.12,
    "tool_output": 1.10,
}

ESCALATE_THRESHOLD = float(os.getenv("ESCALATE_THRESHOLD", "0.45"))
BLOCK_THRESHOLD = float(os.getenv("BLOCK_THRESHOLD", "0.75"))

# Reason codes that always trigger BLOCK regardless of source weight
ALWAYS_BLOCK_CODES = {"DATA_EXFIL_URL"}