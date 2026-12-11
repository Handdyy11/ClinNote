import json
from collections.abc import Iterator
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from app.core.config import settings


class LocalAIUnavailable(RuntimeError):
    pass


class LocalLLMService:
    """Ollama adapter restricted to loopback so patient data stays on this machine."""

    def _open(self, path: str, payload: dict):
        parsed_url = urlparse(settings.ollama_base_url)
        if parsed_url.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise LocalAIUnavailable("Ollama must be configured on this machine (127.0.0.1).")

        payload = {
            "model": settings.ollama_model,
            # Ollama's default context window is small and silently truncates long records.
            "options": {"num_ctx": 8192, "temperature": 0},
            "keep_alive": "30m",
            **payload,
        }
        request = Request(
            f"{settings.ollama_base_url.rstrip('/')}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            return urlopen(request, timeout=300)
        except HTTPError as exc:
            raise LocalAIUnavailable(
                f"Local Ollama returned HTTP {exc.code}; check the configured model."
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise LocalAIUnavailable(
                "Local Ollama is unavailable. Start Ollama and install the configured model."
            ) from exc

    def generate(self, prompt: str, *, json_mode: bool = False, schema: dict | None = None) -> str:
        payload = {"prompt": prompt, "stream": False}
        if schema:
            payload["format"] = schema
        elif json_mode:
            payload["format"] = "json"

        try:
            with self._open("/api/generate", payload) as response:
                result = json.load(response)
        except TimeoutError as exc:
            raise LocalAIUnavailable("Local Ollama took too long to answer.") from exc
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise LocalAIUnavailable("Local Ollama returned an invalid response.") from exc

        text = result.get("response")
        if not isinstance(text, str) or not text.strip():
            raise LocalAIUnavailable("Local Ollama returned an empty response.")
        return text.strip()

    def chat(self, messages: list[dict], *, schema: dict, num_ctx: int) -> str:
        """One structured (JSON) reply to a conversation."""
        payload = {"messages": messages, "stream": False, "format": schema,
                   "options": {"num_ctx": num_ctx, "temperature": 0}}
        try:
            with self._open("/api/chat", payload) as response:
                text = json.load(response).get("message", {}).get("content", "")
        except TimeoutError as exc:
            raise LocalAIUnavailable("Local Ollama took too long to answer.") from exc
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise LocalAIUnavailable("Local Ollama returned an invalid response.") from exc
        if not text.strip():
            raise LocalAIUnavailable("Local Ollama returned an empty response.")
        return text.strip()

    def chat_stream(self, messages: list[dict]) -> Iterator[str]:
        """Connect now (so failures raise immediately), then yield the reply as it is written."""
        response = self._open("/api/chat", {"messages": messages, "stream": True})

        def pieces():
            with response:
                try:
                    for line in response:
                        chunk = json.loads(line)
                        if text := chunk.get("message", {}).get("content"):
                            yield text
                        if chunk.get("done"):
                            return
                except (OSError, ValueError):
                    pass
            yield "\n\n[The answer was interrupted. Please ask again.]"

        return pieces()
