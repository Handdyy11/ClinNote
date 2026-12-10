# ClinNote

ClinNote is a local-first clinical documentation foundation built with React/Vite and FastAPI/SQLAlchemy. It uses synthetic patient records for development. The browser and API communicate over a local network connection; patient records are scoped to the doctor account that created them.

## Development plan

The staged plan is in [outputs/development-plan.md](outputs/development-plan.md). The source tree implements the core authentication, patient, consultation, report and dashboard flows. Implementation limitations are listed below.

## Requirements

- Python 3.11 or newer
- Node.js 20 or newer and npm

## Run the API

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Set SECRET_KEY in .env to a long random value before using this beyond local evaluation.
uvicorn app.main:app --reload
```

The API runs at `http://localhost:8000`. Open `http://localhost:8000/docs` for interactive OpenAPI documentation. SQLite is initialized automatically at `backend/data/clinnote.db`.

To load optional synthetic demo records instead of registering manually, open another backend terminal and run:

```powershell
python -m app.database.seed_demo
```

Demo sign-in: `demo@clinnote.local` / `Demo-ClinNote-2026!`. The seed command is opt-in and idempotent for an existing demo account.

## Run the frontend

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal (usually `http://localhost:5173`). Register a doctor account, then add synthetic patient records. Set `VITE_API_URL` only if the API is hosted at a different local address.

## Main features

- Doctor registration/login, signed JWT sessions, password hashing, protected routes, doctor profile settings.
- Database-backed dashboard metrics and recent consultations.
- Searchable patient records with demographic and emergency-contact details, allergies, and longitudinal history.
- Patient-scoped consultations with draft notes, manual transcript entry, local audio upload, and completion lock.
- Structured clinical report editor, draft saving, explicit doctor finalisation, immutable finalised report, linked amendment draft, and PDF export.
- Audit events for patient access and sensitive record changes. Audit entries contain action/resource identifiers only, not clinical content.
- All records are isolated by doctor ownership checks. Unknown and cross-doctor identifiers return 404.

## Verification

Backend tests live in `backend/tests`. With backend dependencies installed, run from `backend`:

```powershell
pytest
```

## Privacy and AI integration

See [docs/ai-integration.md](docs/ai-integration.md). The local Whisper, Presidio, Ollama and report-generation modules expose clear unavailable states. No AI service is simulated and no external AI API is called. Fonts and patient data do not need an external service.

## Known limitations

- This is a development foundation, not a certified clinical system and not a claim of DPDP Act compliance. Use synthetic information only.
- JWT tokens are browser local storage bearer tokens with a fixed expiry; refresh tokens, revocation, MFA and account recovery are not implemented.
- Self-registration creates the `doctor` role. There is no admin console or multi-role permission matrix yet.
- Patient record deletion, medication/appointment management screens, amendment annotations/reason capture, and full audit-log viewer are pending. The models exist for medication and appointments.
- Audio uploads are limited to 25 MB and stored under `backend/data/audio`; no transcription or audio retention controls are implemented yet.
- PDF export is a basic text report. Long individual lines are clipped and advanced pagination/layout is pending.
- SQLite `create_all` initializes new databases but does not migrate an existing schema.
- The AI adapters are extension points only. Install/configure local dependencies, add privacy review and validation, and verify outputs before enabling any clinical use.
