"""Download/cache the configured Faster-Whisper model for offline use."""

from faster_whisper import WhisperModel

from app.core.config import settings


if __name__ == "__main__":
    WhisperModel(settings.whisper_model, device="cpu", compute_type="int8")
    print(f"Cached Whisper model '{settings.whisper_model}' for offline transcription.")
