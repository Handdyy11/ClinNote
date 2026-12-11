from threading import Lock

from app.core.config import settings


class WhisperUnavailable(RuntimeError):
    pass


def load_audio(path: str):
    """Decode any supported file to 16 kHz mono samples.

    faster-whisper's own decoder passes an argument that newer PyAV releases reject.
    """
    import av
    import numpy as np

    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks = []
    with av.open(path) as container:
        for frame in container.decode(audio=0):
            chunks += [out.to_ndarray().reshape(-1) for out in resampler.resample(frame)]
        chunks += [out.to_ndarray().reshape(-1) for out in resampler.resample(None)]
    return np.concatenate(chunks).astype(np.float32) / 32768.0


class WhisperService:
    """CPU Whisper transcription adapter. Audio is processed on this machine."""

    _model = None
    _model_lock = Lock()

    def transcribe(self, local_audio_path: str, model_name: str | None = None, vocabulary: str = "") -> str:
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
                            # Never contact the model host while handling patient audio.
                            local_files_only=True,
                        )
                    except (OSError, RuntimeError, ValueError) as exc:
                        raise WhisperUnavailable(
                            "The local Whisper model is not downloaded. Run: python -m app.ai.download_whisper"
                        ) from exc

        try:
            segments, _ = self._model.transcribe(
                load_audio(local_audio_path),
                beam_size=5,
                vad_filter=True,
                # Spelling hints for the patient's medicine and allergy names.
                initial_prompt=vocabulary or None,
            )
            text = " ".join(segment.text.strip() for segment in segments if segment.text.strip())
        except (OSError, RuntimeError, ValueError, IndexError) as exc:
            raise ValueError("The recording could not be read. Please record again.") from exc
        if not text:
            raise ValueError("No speech was detected in the recording.")
        return text
