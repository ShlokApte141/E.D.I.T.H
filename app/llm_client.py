import httpx
from app.config import FALLBACK_MODEL, OLLAMA_BASE_URL, PRIMARY_MODEL


def generate_response(prompt: str, system_prompt: str | None = None, timeout: float = 30.0) -> tuple[str, str]:
    """
    Send a prompt to local Ollama.
    Tries PRIMARY_MODEL first, then falls back to FALLBACK_MODEL.

    Returns:
        (response_text, model_used)
    Raises:
        RuntimeError if both models fail or Ollama is unreachable.
    """
    url = f"{OLLAMA_BASE_URL.rstrip('/')}/api/chat"

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    errors = []
    for model_name in [PRIMARY_MODEL, FALLBACK_MODEL]:
        payload = {
            "model": model_name,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": "30m",
        }
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                text = data.get("message", {}).get("content", "").strip()
                if text:
                    return text, model_name
                errors.append(f"{model_name}: empty response")
        except Exception as exc:
            errors.append(f"{model_name}: {exc}")

    raise RuntimeError("Ollama unavailable or both models failed -> " + " | ".join(errors))