# ClinNote Development Plan

## Objective
Build a privacy-first clinical documentation platform with a React/Vite client and a FastAPI/SQLAlchemy service backed by SQLite. Use synthetic data, local authentication, explicit doctor approval for reports, and clear unavailable states for unconnected AI services.

## Stages
1. **Architecture and setup** — establish separate frontend/backend trees, configuration, local run instructions, and API documentation.
2. **Authentication and database** — SQLAlchemy entities, SQLite initialization, password hashing, JWT sessions, doctor ownership scoping, and audit events.
3. **Dashboard and patient management** — database-backed metrics, searchable patient CRUD, profile pages, and synthetic seed records.
4. **Patient workspace and history** — allergies, conditions/history, medications, prior consultations, reports, amendments, and prominent safety context.
5. **Consultations** — create/edit drafts, patient association, notes, transcript storage, and audio upload metadata/storage.
6. **Clinical reports** — structured draft editing, preview/export, explicit finalisation, read-only finalised reports, and amendment flow.
7. **AI interfaces** — local Whisper/Presidio/Ollama interfaces with truthful unavailable responses and setup documentation; no external inference calls.
8. **Verification and handoff** — tests for auth, ownership, CRUD and report transitions; run instructions, `.env.example`, limitations, and API docs.

## Security and clinical safeguards
- Scope every patient-specific query to the authenticated doctor and return 404 for inaccessible records.
- Never log clinical text, audio, tokens, or passwords.
- Require an explicit authenticated action to finalise a report; amendments retain the original signed record.
- Seed synthetic examples only. AI modules remain unavailable until local dependencies/services are configured.

## Initial implementation choices
- SQLAlchemy 2.x and Pydantic 2 on the backend; SQLite in development.
- React, Vite, React Router, Axios, and Tailwind-compatible CSS tokens on the frontend.
- JWT access tokens and bcrypt password hashing. Local single-doctor registration defaults to the `doctor` role.
- Audio is stored locally under backend data storage with generated names; no cloud upload.
