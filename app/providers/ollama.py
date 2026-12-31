import httpx


class OllamaProvider:
    def __init__(
        self,
        base_url: str,
        primary_model: str,
        fallback_model: str,
        timeout: float = 30.0,
    ):
        self.url = f"{base_url.rstrip('/')}/api/chat"
        self.models = [primary_model, fallback_model]
        self.client = httpx.Client(timeout=timeout)

    def generate(self, prompt: str, system_prompt: str | None = None) -> tuple[str, str]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        errors = []
        for model_name in self.models:
            payload = {
                "model": model_name,
                "messages": messages,
                "stream": False,
                "think": False,
                "keep_alive": "30m",
            }
            try:
                resp = self.client.post(self.url, json=payload)
                resp.raise_for_status()
                text = resp.json().get("message", {}).get("content", "").strip()
                if text:
                    return text, model_name
                errors.append(f"{model_name}: empty response")
            except Exception as exc:
                errors.append(f"{model_name}: {exc}")

        raise RuntimeError("Ollama unavailable -> " + " | ".join(errors))

    def close(self) -> None:
        self.client.close()