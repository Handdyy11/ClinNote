class PresidioService:
    """Local PII detection interface; install and configure Presidio before use."""
    available = False
    def redact(self, text: str) -> str:
        raise RuntimeError("Microsoft Presidio is not configured; no privacy transformation was applied.")
