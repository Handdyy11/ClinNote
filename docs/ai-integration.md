# Local AI integration notes

AI adapters live in `backend/app/ai/` and intentionally raise clear unavailable errors until local services are configured. They do not call a cloud inference API.

## Intended local pipeline

1. Keep uploaded audio in the configured local storage directory and validate its type/size.
2. Transcribe with a locally installed Whisper model. Record that the result is machine generated and preserve the original audio according to an explicit retention policy.
3. Run Microsoft Presidio locally for PII detection/redaction where the workflow requires it. Do not assume redaction is complete; have a clinician review the result.
4. Send only approved, minimized context to a locally hosted Ollama endpoint. Configure its base URL and model using `OLLAMA_BASE_URL` and `OLLAMA_MODEL`; default model name is Qwen 2.5 7B.
5. Parse model output into the `StructuredReport` Pydantic schema, reject invalid output, and save only to a report draft.
6. Show provenance and warnings in the user interface. A clinician must review and explicitly finalise every report.

## Setup guidance

- Install Ollama on the same trusted machine/network as the API, pull a supported Qwen model, and restrict the Ollama listener to localhost or an authenticated private network.
- Install Whisper and its system dependencies locally, choose a model size that fits the workstation, and confirm audio never leaves local storage.
- Install Presidio Analyzer and the language-specific recognizers locally. Configure recognizers and evaluate recall against synthetic clinical examples before processing any real data.
- Implement health checks for model availability, timeouts, cancellation, resource limits, provenance, and audit events before wiring adapters into routes.
- Do not put patient text, audio, model prompts, credentials, or outputs into standard application logs.

The current API reports AI as not configured. Uploading audio stores it locally; it does not generate a transcript. Report forms are manual and do not claim AI provenance.
