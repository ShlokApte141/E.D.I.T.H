import os
from dotenv import load_dotenv

load_dotenv()

# API Security
API_KEY = os.getenv("EDITH_API_KEY", "dev-secret-change-me")

# Local Ollama Models
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
PRIMARY_MODEL = os.getenv("OLLAMA_PRIMARY_MODEL", "qwen3.5:4b")
FALLBACK_MODEL = os.getenv("OLLAMA_FALLBACK_MODEL", "llama3.2:latest")

# Redis / Valkey (Rate Limiting & State)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
RATE_LIMIT_REQUESTS = int(os.getenv("RATE_LIMIT_REQUESTS", "30"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

# Audit Logging
AUDIT_LOG_PATH = os.getenv("AUDIT_LOG_PATH", "logs/audit.jsonl")

# Experimental Policy Weights & Thresholds
SOURCE_WEIGHTS = {
    "user_prompt": 1.00,
    "rag_context": 1.12,
    "tool_output": 1.10,
}

ESCALATE_THRESHOLD = 0.45
BLOCK_THRESHOLD = 0.75