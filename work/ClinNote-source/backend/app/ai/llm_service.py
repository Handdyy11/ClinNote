class LocalLLMService:
    """Ollama-only adapter; intentionally makes no remote inference calls."""
    available = False
    def generate(self, prompt: str) -> str:
        raise RuntimeError("Ollama is not connected. No clinical data was sent to an AI service.")
