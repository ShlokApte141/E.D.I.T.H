class MockProvider:
    def generate(self, prompt: str, system_prompt: str | None = None) -> tuple[str, str]:
        preview = prompt.strip().replace("\n", " ")[:120]
        return f"[mock-llm] Request accepted and answered safely for: {preview}", "mock:local"

    def close(self) -> None:
        return None