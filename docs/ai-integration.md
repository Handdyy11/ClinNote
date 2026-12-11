# Local AI setup

ClinNote can run transcription and patient-scoped language-model features locally. It does not need an LLM API key. Use synthetic records only: this is a development prototype, not a certified clinical system.

## Offline transcription with Faster-Whisper

On a patient's Transcript tab, **Record discussion** records from the microphone. **Stop and fill report** then runs: local Whisper transcript, local Ollama draft, filled into the editable report. Nothing is saved to the report or finalised until the doctor does it. An existing audio or video file (up to 100 MB) can be uploaded instead.

Download the model once (needs internet), from the `backend` folder:

```powershell
python -m app.ai.download_whisper
```

Set `WHISPER_MODEL` in `.env` (`small` is recommended; `base` is faster and less accurate). After the download, the app loads the model with `local_files_only`, so transcription never contacts the model host.

Privacy:

- Audio goes only from the browser on this computer to the local API. Browser speech recognition is not used, because it can send audio to an online service.
- The recording is deleted once its transcript is saved. If transcription fails, it is kept in `backend/data/audio` (ignored by git) so it can be retried. `KEEP_AUDIO=true` keeps all recordings.
- Transcripts and reports are stored **unencrypted** in the SQLite database. Use synthetic data only.
- Tell the patient before recording.

The draft is checked for figures that are not in the transcript and for recorded allergens listed under medications. These checks do not catch every mistake.

## Local summaries, Q&A, and report drafts with Ollama

Install Ollama on the same computer as the API, start it, and pull the configured model:

```powershell
ollama pull qwen2.5:7b
```

On a laptop without a dedicated GPU, `qwen2.5:3b` is much faster: pull it and set `OLLAMA_MODEL=qwen2.5:3b` in `backend/.env`.

`OLLAMA_BASE_URL` defaults to `http://127.0.0.1:11434`; ClinNote rejects non-loopback hosts before sending patient context. Set `OLLAMA_MODEL` in `backend/.env` if you use a different local model. AI Summary and Clinical Assistant answer using the current patient's recorded data. If Ollama is unavailable, the UI shows an explicit error rather than fabricated output.

### Patient AI summary

Opening a patient builds a briefing from every report (signed reports and labelled drafts) and visit note: overview, points to check, conditions and a dated timeline. Allergies, current medications and the last signed plan are shown directly from the database, not written by the model. The result is cached in the `patient_summaries` table and rebuilt only when the record or model changes (or on Regenerate). Very long records drop their oldest entries, and the UI says how many.

To try it on synthetic data, run these from `backend`, then open Sameera Pawar:

```powershell
python -m app.database.seed_demo
```

```powershell
python -m app.database.seed_summary_demo
```

### Clinical Assistant (chat)

The chat sends the model this patient's full record, appointments, and the last six turns, so follow-up questions work. Next appointment, follow-up due, readings by date and each report's medicines are worked out in code and given to the model, because small models misread dates and skip entries. Answers stream in as they are written and can be stopped. They come from the record only, not general medical knowledge. Chat history is kept in the browser until you leave the patient; it is not saved.

“Generate draft from transcript” returns structured content to the editor; it does not save or finalise the report automatically. A clinician must verify every field and explicitly save/finalise. Model output may be incomplete or incorrect and is not a diagnosis or treatment recommendation.

## Uploaded reports

Lab, imaging, prescription and other reports can be uploaded on the patient page (PDF, JPG/PNG, .docx or .txt, up to 15 MB). Files are saved in `backend/data/documents` (ignored by git) and their text in the SQLite database.

- Text is read on this computer: directly from PDFs and Word files, and with RapidOCR for photos and scans. Install with `pip install -r requirements.txt` (OCR needs Python 3.12 or earlier).
- Results outside their printed reference range, and a report's "Impression" or "Conclusion", are picked out by code rather than by the language model.
- The AI summary and chat include uploaded reports. "Generate draft from transcript" adds results from reports uploaded since the last signed report to Clinical findings; "Add to report" does the same for one file.
- OCR can misread a photo, so the doctor should open the original before relying on a value. Handwriting is not read reliably.
- Synthetic samples are in `outputs/sample-reports`.

## Personal-detail masking

Every text sent to Ollama (summary, chat question and history, report draft) is masked first, on this computer:

1. details already on file: the patient's name, patient ID, phone, email, date of birth and emergency contact, and the doctor's name, clinic and registration number;
2. fixed rules: phone numbers, email, links, Aadhaar, PAN, ABHA, record numbers, labelled names and addresses, PIN codes;
3. Microsoft Presidio with the spaCy model `en_core_web_md` for other people's names and places.

The model sees placeholders such as `[PATIENT]` or `[PHONE_1]`, which are swapped back in its answer. The mapping is kept in memory for one request and is not stored or logged. If masking cannot load, nothing is sent to the model.

Limits: automatic detection can miss an unusual name or an address written without a label. The stored record keeps the original text. “Preview what the AI sees” on the Transcript tab shows the masked version.

## Suggested questions

The chat suggests questions from the patient's own record (abnormal uploaded results, allergies, readings with a trend, the last advice, medicines, appointments). They are built by code, not by the model. Questions about how blood pressure, HbA1c, fasting glucose or weight changed are also answered straight from the record, so no value is dropped or misread.

## Data handling notes

- Recordings are deleted after successful transcription unless KEEP_AUDIO=true.
- Transcripts, AI output, and reports are stored in the local SQLite database. Audit events record actions, not clinical text.
- Personal details are masked before any model call (see below). The database and uploaded files are not encrypted. Do not use real patient information or expose the development API publicly.
