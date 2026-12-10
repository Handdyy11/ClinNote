# ClinNote Project Handover

## 1. Background and objective

ClinNote is a privacy-first clinical documentation foundation requested as a functional web app rather than a static UI. The goal is to let doctors manage synthetic patient records, longitudinal history, consultations, structured reports, and eventually local AI-assisted workflows. Patient data must stay local; AI must be clearly unavailable until local models are configured, and a doctor must explicitly approve reports.

## 2. What has been built

- A React/Vite frontend with authentication screens, dashboard, patient directory and profile, consultations, report editor, settings, responsive layout, and API client.
- A FastAPI backend with SQLAlchemy and SQLite, doctor registration/login, JWT authentication, hashed passwords, doctor ownership checks, patient/history/allergy records, consultations/transcripts/audio upload, clinical report drafts/finalisation/amendment, PDF export, dashboard metrics, appointments and medication models/endpoints, and audit events.
- Opt-in synthetic seed data: three patients, history/allergy/medication examples, a consultation and draft report, and an upcoming appointment.
- Unavailable-only AI service interfaces for local Whisper, Presidio, Ollama/Qwen, report generation, and clinical question answering. No external AI APIs are called.
- Setup documentation, `.env.example`, tests, AI integration notes, and an implementation plan.

## 3. Technologies and architecture

- **Frontend:** React 18, Vite 6, React Router 7.18.7, Axios, Tailwind CSS, Lucide icons.
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, JWT (`python-jose`), Passlib/bcrypt, ReportLab for PDF export.
- **Database:** local SQLite at `backend/data/clinnote.db` when commands are run from `backend`.
- **Structure:** separate `frontend/` and `backend/` trees; backend modules separated into API, models, schemas, services, core, database, and AI.

## 4. Decisions and issues

- SQLite was selected for the local demo; no hosted database is required.
- The AI adapters intentionally raise clear unavailable errors; report forms are manual and reports are never automatically finalised.
- Tests use an isolated in-memory SQLite database so they do not erase the local demo database.
- The Patients page displayed “Could not load patients.” Investigation found no API process listening on the frontend’s configured port when checked. The app had been hiding the actual network error.
- The frontend now defaults to `http://localhost:8765/api` and its patient-load error explains how to start the backend. The README’s run command was changed to port 8765 because port 8000 was blocked in the execution environment. A temporary API run on 8765 previously returned `/health` successfully and `/docs` with HTTP 200.
- A later attempt to start the API in a hidden process on 8765 did not become ready. A foreground start was then interrupted by the user. **Check whether a backend process is currently running before starting another one.**
- The source ZIP was created before the latest troubleshooting edits. It is now stale: it still has the prior frontend API configuration and does not contain the new API error helper or `frontend/.env.example`. The live source in the project folder is more current.
- The Vite production build could not be run because Windows Application Control blocked Rollup’s native module. This is an environment restriction; frontend JS/JSX parsing succeeded.

## 5. Current progress

### Completed and verified

- Backend pytest suite: **4 passed**. It covers authentication, patient ownership isolation, search/update/dashboard counts, consultation transcript and completion lock, and report draft/finalisation/amendment behavior.
- API startup check: `/health` returned `{"status":"ok","ai_services":"not_configured"}` and `/docs` returned HTTP 200 during a temporary run on port 8765.
- Python source compilation succeeded; all 12 frontend JS/JSX files parsed successfully.
- `npm audit --omit=dev` reported **zero vulnerabilities** after upgrading React Router.
- The synthetic demo seed script was run against the local SQLite database.

### Incomplete or pending

- Rebuild `outputs/ClinNote-source.zip` so it matches the current workspace source.
- Confirm the API is running at port 8765 and verify the browser can load `/api/patients`; the final troubleshooting server start was not confirmed.
- The production frontend bundle remains unverified due to the Rollup application-control block.
- Medication and appointment management screens, clinical observation capture, an audit log viewer, and amendment reason capture are not implemented yet. Medication/appointment models and some APIs exist.
- JWT refresh/revocation, MFA/account recovery, database migrations, and audio retention controls are pending. The local AI adapters are interfaces only.

## 6. Next steps and priorities

1. Check port 8765 and start the backend from the project’s `backend/` folder:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   uvicorn app.main:app --reload --port 8765
   ```

   Then confirm `http://localhost:8765/health` and `http://localhost:8765/docs` load.

2. Run the frontend from `frontend/` with `npm run dev`. If Vite was already running before the API URL change, restart it so the current configuration is loaded. Confirm `frontend/.env.example` contains `VITE_API_URL=http://localhost:8765/api` if using an env file.

3. Refresh the app and sign in again if it reports an expired session. With no persistent `SECRET_KEY` in `backend/.env`, tokens use a generated per-process key and become invalid after a backend restart.

4. If the demo SQLite file is absent, from `backend/` run `python -m app.database.seed_demo`. Demo account: `demo@clinnote.local` / `Demo-ClinNote-2026!`.

5. Recreate the source archive from the current source, excluding `node_modules/`, `backend/.venv/`, Python cache folders, and `backend/data/`. Then continue the pending screens and features above.

## Project locations

- Workspace: `C:\Users\harsh\Documents\Codex\2026-12-10\files-pasted-by-the-user-project`
- Plan: `outputs/development-plan.md`
- Source archive (currently stale; refresh before sharing): `outputs/ClinNote-source.zip`
- This handover: `outputs/ClinNote-handover.md`

Use synthetic records only. ClinNote is a development foundation and does not claim DPDP Act compliance or clinical certification.
