import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from app.core.config import settings


class LocalAIUnavailable(RuntimeError):
    pass


class LocalLLMService:
    """Ollama adapter restricted to loopback so patient data stays on this machine."""

    def generate(self, prompt: str, *, json_mode: bool = False) -> str:
        parsed_url = urlparse(settings.ollama_base_url)
        if parsed_url.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise LocalAIUnavailable("Ollama must be configured on this machine (127.0.0.1).")

        payload = {
            "model": settings.ollama_model,
            "prompt": prompt,
            "stream": False,
        }
        if json_mode:
            payload["format"] = "json"

        request = Request(
            f"{settings.ollama_base_url.rstrip('/')}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=180) as response:
                result = json.load(response)
        except HTTPError as exc:
            raise LocalAIUnavailable(
                f"Local Ollama returned HTTP {exc.code}; check the configured model."
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise LocalAIUnavailable(
                "Local Ollama is unavailable. Start Ollama and install the configured model."
            ) from exc
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise LocalAIUnavailable("Local Ollama returned an invalid response.") from exc

        text = result.get("response")
        if not isinstance(text, str) or not text.strip():
            raise LocalAIUnavailable("Local Ollama returned an empty response.")
        return text.strip()
