class WhisperService:
    """Local transcription adapter. No audio leaves this machine."""
    available = False
    def transcribe(self, local_audio_path: str) -> str:
        raise RuntimeError("Local Whisper is not configured. Audio remains stored locally and no transcript was generated.")
