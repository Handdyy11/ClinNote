from threading import Lock

from app.core.config import settings


class WhisperUnavailable(RuntimeError):
    pass


class WhisperService:
    """CPU Whisper transcription adapter. Audio is processed on this machine."""

    _model = None
    _model_lock = Lock()

    def transcribe(self, local_audio_path: str, model_name: str | None = None) -> str:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise WhisperUnavailable(
                "Offline transcription requires faster-whisper. Install backend requirements first."
            ) from exc

        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    try:
                        self._model = WhisperModel(
                            model_name or settings.whisper_model,
                            device="cpu",
                            compute_type="int8",
                        )
                    except (OSError, RuntimeError, ValueError) as exc:
                        raise WhisperUnavailable(
                            "Could not load the local Whisper model. Cache the configured model and retry."
                        ) from exc

        segments, _ = self._model.transcribe(
            local_audio_path,
            beam_size=5,
            vad_filter=True,
        )
        text = " ".join(segment.text.strip() for segment in segments if segment.text.strip())
        if not text:
            raise ValueError("No speech was detected in the uploaded recording.")
        return text
