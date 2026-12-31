from typing import Protocol


class LLMProvider(Protocol):
    def generate(self, prompt: str, system_prompt: str | None = None) -> tuple[str, str]:
        """Return (reply_text, model_used)."""
        ...

    def close(self) -> None:
        ...