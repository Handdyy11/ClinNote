# Local AI setup

ClinNote can run transcription and patient-scoped language-model features locally. It does not need an LLM API key. Use synthetic records only: this is a development prototype, not a certified clinical system.

## Offline transcription with Faster-Whisper

The API accepts audio and video files (including WAV, MP3, M4A, WebM, MP4, MOV, and MKV) up to 100 MB. Files are stored under `backend/data/audio`. Faster-Whisper runs on CPU with int8 quantization and saves the transcript to the selected consultation. Audio/video is not sent to an external transcription service.

From the `backend` folder, install the Python requirements and download/cache the configured model:

```powershell
python -m pip install -r requirements.txt
python -m app.ai.download_whisper
```

The first model download requires internet access. Once the model is cached, transcription can run offline. `WHISPER_MODEL` in `.env` defaults to `base`; larger models generally need more memory and take longer. If model loading fails, use the Transcript tab's retry action after installing/caching the model.

## Local summaries, Q&A, and report drafts with Ollama

Install Ollama on the same computer as the API, start it, and pull the configured model:

```powershell
ollama pull qwen2.5:7b
```

`OLLAMA_BASE_URL` defaults to `http://127.0.0.1:11434`; ClinNote rejects non-loopback hosts before sending patient context. Set `OLLAMA_MODEL` in `backend/.env` if you use a different local model. AI Summary and Clinical Assistant answer using the current patient's recorded data. If Ollama is unavailable, the UI shows an explicit error rather than fabricated output.

“Generate draft from transcript” returns structured content to the editor; it does not save or finalise the report automatically. A clinician must verify every field and explicitly save/finalise. Model output may be incomplete or incorrect and is not a diagnosis or treatment recommendation.

## Data handling notes

- The original media remains on disk after transcription; remove it only according to a deliberate retention policy.
- Transcripts, AI output, and reports are stored in the local SQLite database. Audit events record actions, not clinical text.
- No PII redaction is active in this prototype. Do not use real patient information or expose the development API publicly.
