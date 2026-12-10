import json
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from app.main import app
from app.database.session import Base, get_db

test_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

def override_get_db():
    from sqlalchemy.orm import sessionmaker
    session = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)()
    try: yield session
    finally: session.close()

@pytest.fixture(autouse=True)
def isolated_database():
    Base.metadata.drop_all(test_engine)
    Base.metadata.create_all(test_engine)

app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)

def account(email):
    r = client.post("/api/auth/register", json={"name": "Demo Doctor", "email": email, "password": "secure-demo-pass-123"})
    assert r.status_code == 201
    return {"Authorization": "Bearer " + r.json()["access_token"]}

def test_auth_patient_ownership_and_report_transitions():
    h1 = account("doc-one@example.com")
    h2 = account("doc-two@example.com")
    p = client.post("/api/patients", headers=h1, json={"full_name": "Synthetic Patient", "date_of_birth": "1990-01-01", "gender": "Female"})
    assert p.status_code == 201
    patient_id = p.json()["id"]
    assert client.get(f"/api/patients/{patient_id}", headers=h2).status_code == 404
    report = client.post("/api/reports", headers=h1, json={"patient_id": patient_id, "chief_complaint": "Synthetic example"})
    assert report.status_code == 201
    report_id = report.json()["id"]
    updated = client.patch(f"/api/reports/{report_id}", headers=h1, json={"diagnosis": "Pending clinician review"})
    assert updated.status_code == 200 and updated.json()["chief_complaint"] == "Synthetic example"
    assert client.post(f"/api/reports/{report_id}/finalise", headers=h1).json()["status"] == "finalised"
    assert client.patch(f"/api/reports/{report_id}", headers=h1, json={"diagnosis": "change"}).status_code == 409
    amendment = client.post(f"/api/reports/{report_id}/amend", headers=h1)
    assert amendment.status_code == 201 and amendment.json()["amended_from_id"] == report_id

def test_invalid_login():
    assert client.post("/api/auth/login", json={"email": "missing@example.com", "password": "wrong"}).status_code == 401

def test_patient_search_update_and_dashboard_metrics():
    headers = account("crud-doctor@example.com")
    created = client.post("/api/patients", headers=headers, json={"full_name": "Avery Sample", "date_of_birth": "1985-06-14", "gender": "Female"})
    assert created.status_code == 201
    patient_id = created.json()["id"]
    assert len(client.get("/api/patients?q=Avery", headers=headers).json()) == 1
    updated = client.patch(f"/api/patients/{patient_id}", headers=headers, json={"full_name": "Avery Updated", "date_of_birth": "1985-06-14", "gender": "Female", "phone": "555-0100"})
    assert updated.status_code == 200 and updated.json()["phone"] == "555-0100"
    dashboard = client.get("/api/dashboard", headers=headers)
    assert dashboard.status_code == 200 and dashboard.json()["total_patients"] == 1

def test_dashboard_appointments_recent_patients_and_income_estimate():
    headers = account("dashboard-doctor@example.com")
    patient = client.post(
        "/api/patients",
        headers=headers,
        json={"full_name": "Morgan Sample", "date_of_birth": "1987-03-15"},
    ).json()
    starts_at = datetime.now(timezone.utc) + timedelta(hours=1)
    appointment = client.post(
        f"/api/patients/{patient['id']}/appointments",
        headers=headers,
        json={
            "patient_id": patient["id"],
            "starts_at": starts_at.isoformat(),
            "reason": "Synthetic follow-up",
        },
    )
    assert appointment.status_code == 201

    consultation = client.post(
        "/api/consultations",
        headers=headers,
        json={"patient_id": patient["id"], "notes": "Synthetic visit"},
    )
    consultation_id = consultation.json()["id"]
    assert client.patch(
        f"/api/consultations/{consultation_id}",
        headers=headers,
        json={"status": "completed"},
    ).status_code == 200

    dashboard = client.get("/api/dashboard", headers=headers)
    assert dashboard.status_code == 200
    result = dashboard.json()
    assert result["patients_treated_today"] == 1
    assert result["treated_this_week"] == 1
    assert result["pending_appointments"] == 1
    assert result["today_appointments"][0]["patient_name"] == "Morgan Sample"
    assert result["recent_patients"][0]["patient_code"] == patient["patient_code"]
    assert result["income_report"]["is_estimate"] is True

def test_consultation_notes_transcript_and_completion_lock():
    headers = account("consult-doctor@example.com")
    patient = client.post("/api/patients", headers=headers, json={"full_name": "Riley Synthetic", "date_of_birth": "1992-02-02"}).json()
    consultation = client.post("/api/consultations", headers=headers, json={"patient_id": patient["id"], "notes": "Draft note"})
    assert consultation.status_code == 201
    cid = consultation.json()["id"]
    assert client.put(f"/api/consultations/{cid}/transcript", headers=headers, json={"text": "Manually reviewed transcript"}).status_code == 200
    assert client.patch(f"/api/consultations/{cid}", headers=headers, json={"status": "completed"}).status_code == 200
    assert client.patch(f"/api/consultations/{cid}", headers=headers, json={"notes": "Late edit"}).status_code == 409

def test_local_ai_endpoints_are_patient_scoped_and_generate_reviewable_drafts(monkeypatch):
    from app.api import clinical_ai

    fields = {
        "chief_complaint": "Follow-up visit",
        "history_present_illness": "Patient reports improvement.",
        "medical_history": "",
        "clinical_findings": "",
        "diagnosis": "",
        "medications": "",
        "treatment_plan": "",
        "advice": "",
        "follow_up": "",
    }

    def fake_generate(prompt, *, json_mode=False):
        return json.dumps(fields) if json_mode else "Recorded history summary."

    monkeypatch.setattr(clinical_ai.llm, "generate", fake_generate)
    owner = account("local-ai-owner@example.com")
    other_doctor = account("local-ai-other@example.com")
    patient = client.post(
        "/api/patients",
        headers=owner,
        json={"full_name": "Local AI Patient", "date_of_birth": "1980-05-01"},
    ).json()

    summary = client.post(f"/api/ai/patients/{patient['id']}/summary", headers=owner)
    assert summary.status_code == 200
    assert summary.json()["source"] == "local_ollama"
    assert summary.json()["summary"] == "Recorded history summary."
    assert client.post(
        f"/api/ai/patients/{patient['id']}/assistant",
        headers=owner,
        json={"question": "Which allergies are recorded?"},
    ).status_code == 200
    assert client.post(
        f"/api/ai/patients/{patient['id']}/summary",
        headers=other_doctor,
    ).status_code == 404

    draft = client.post(
        "/api/ai/reports/draft",
        headers=owner,
        json={"patient_id": patient["id"], "transcript": "Follow-up visit. Patient reports improvement."},
    )
    assert draft.status_code == 200
    assert draft.json()["chief_complaint"] == "Follow-up visit"

def test_uploaded_audio_can_be_transcribed_locally(monkeypatch, tmp_path):
    from app.api import consultations

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(consultations.whisper, "transcribe", lambda path, model: "Synthetic local transcript.")
    headers = account("transcription-doctor@example.com")
    patient = client.post(
        "/api/patients",
        headers=headers,
        json={"full_name": "Transcription Patient", "date_of_birth": "1985-01-03"},
    ).json()
    consultation = client.post(
        "/api/consultations",
        headers=headers,
        json={"patient_id": patient["id"]},
    ).json()

    uploaded = client.post(
        f"/api/consultations/{consultation['id']}/audio",
        headers=headers,
        files={"audio": ("visit.mp4", b"synthetic-media", "video/mp4")},
    )
    assert uploaded.status_code == 201
    assert uploaded.json()["status"] == "stored_locally"

    transcript = client.post(
        f"/api/consultations/{consultation['id']}/transcribe",
        headers=headers,
    )
    assert transcript.status_code == 200
    assert transcript.json() == {
        "text": "Synthetic local transcript.",
        "source": "faster-whisper",
    }
