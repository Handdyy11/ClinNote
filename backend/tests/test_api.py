import json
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

    summary_calls = []

    def fake_generate(prompt, *, json_mode=False, schema=None):
        if schema and "overview" in schema["properties"]:
            summary_calls.append(prompt)
            return json.dumps({
                "overview": "Recorded history summary 999.",
                "conditions": [],
                "timeline": [{"date": "1999-01-01", "event": "Date that is not in the record"}],
                "observations": [],
            })
        raise AssertionError("unexpected prompt")

    chats = []

    def fake_chat_stream(messages):
        chats.append(messages)
        return iter(["Recorded ", "answer."])

    monkeypatch.setattr(clinical_ai.llm, "generate", fake_generate)
    monkeypatch.setattr(clinical_ai.llm, "chat_stream", fake_chat_stream)
    monkeypatch.setattr(clinical_ai.llm, "chat", lambda messages, **_: json.dumps(fields))
    owner = account("local-ai-owner@example.com")
    other_doctor = account("local-ai-other@example.com")
    patient = client.post(
        "/api/patients",
        headers=owner,
        json={"full_name": "Local AI Patient", "date_of_birth": "1980-05-01"},
    ).json()

    url = f"/api/ai/patients/{patient['id']}/summary"
    empty = client.post(url, headers=owner)
    assert empty.status_code == 200 and empty.json()["summary"] is None
    assert not summary_calls

    client.post("/api/reports", headers=owner, json={"patient_id": patient["id"], "diagnosis": "Synthetic hypertension"})
    summary = client.post(url, headers=owner)
    assert summary.status_code == 200
    assert summary.json()["source"] == "local_ollama"
    assert summary.json()["summary"]["overview"] == "Recorded history summary 999."
    assert summary.json()["unverified_figures"] == ["999"]
    assert summary.json()["summary"]["timeline"] == []
    assert summary.json()["sources"]["reports"] == 1
    assert "Synthetic hypertension" in summary_calls[0]

    client.post(url, headers=owner)
    assert len(summary_calls) == 1  # unchanged record is served from cache
    client.post(f"{url}?refresh=true", headers=owner)
    assert len(summary_calls) == 2
    client.post(f"/api/patients/{patient['id']}/allergies", headers=owner, json={"substance": "Synthetic allergen"})
    client.post(url, headers=owner)
    assert len(summary_calls) == 3  # changed record is summarised again
    chat_url = f"/api/ai/patients/{patient['id']}/assistant"
    reply = client.post(
        chat_url,
        headers=owner,
        json={"question": "And what was it before?", "history": [{"question": "Diagnosis?", "answer": "Hypertension."}]},
    )
    assert reply.status_code == 200 and reply.text == "Recorded answer."
    assert [m["role"] for m in chats[0]] == ["system", "user", "assistant", "user"]
    assert "Synthetic hypertension" in chats[0][0]["content"]
    assert "Synthetic allergen" in chats[0][0]["content"]
    assert client.post(chat_url, headers=other_doctor, json={"question": "Allergies?"}).status_code == 404
    assert len(chats) == 1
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
    assert draft.json()["warnings"] == []

def test_uploaded_audio_can_be_transcribed_locally(monkeypatch, tmp_path):
    from app.api import consultations

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(consultations.whisper, "transcribe", lambda path, model, vocabulary="": "Synthetic local transcript.")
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
        "audio_deleted": True,
    }
    assert list((tmp_path / "data" / "audio").iterdir()) == []
    saved = client.get(f"/api/patients/{patient['id']}", headers=headers).json()["consultations"][0]
    assert saved["audio_filename"] is None
    assert saved["transcript"]["text"] == "Synthetic local transcript."


def test_draft_warnings_catch_invented_figures_and_recorded_allergies():
    from app.ai.report_generator import StructuredReport, draft_warnings

    said = "Blood pressure is 134 over 86. Take azithromycin 500 mg."
    ok = StructuredReport(clinical_findings="BP 134/86", medications="Azithromycin 500 mg")
    assert draft_warnings(ok, said, ["Amoxicillin"]) == []
    bad = StructuredReport(medications="Amoxicillin 250 mg")
    warnings = draft_warnings(bad, said, ["Amoxicillin"])
    assert "250" in warnings[0] and "allergy" in warnings[1]


def test_unsupported_diagnosis_and_follow_up_are_removed():
    from app.ai.report_generator import StructuredReport, draft_warnings, remove_unsupported

    said = "My sugar is high. Fasting glucose is 162. Continue metformin for five days."
    draft = remove_unsupported(StructuredReport(diagnosis="Pre-diabetes", follow_up="In ten days", medications="Metformin for 5 days"), said)
    assert draft.diagnosis == "" and draft.follow_up == ""
    assert draft_warnings(draft, said, []) == []
    kept = remove_unsupported(StructuredReport(diagnosis="Viral fever", follow_up="In 3 days"), "This is a viral fever. Come back in three days.")
    assert kept.diagnosis == "Viral fever" and kept.follow_up == "In 3 days"


def test_out_of_range_results_are_found_from_the_printed_range():
    from app.ai.document_reader import abnormal_results, impression

    text = "\n".join([
        "Haemoglobin 12.8 g/dL 12.0 - 15.5",
        "HbA1c 7.2 % 4.0-5.6",
        "Vitamin B12 168 pg/mL 200-900",
        "LDL Cholesterol 118 mg/dL < 100",
        "HDL Cholesterol 52 mg/dL > 40",
        "Platelet Count 1,00,000 /uL 1,50,000 - 4,50,000",
        "WBC 11.8 10^3/uL 4.0 - 11.0",
        "Date: 08-12-2026",
        "Impression: Grade 1 fatty liver.",
        "Dr. Example, Radiologist",
    ])
    assert [line.split()[0] for line in abnormal_results(text)] == ["HbA1c", "Vitamin", "LDL", "Platelet", "WBC"]
    assert impression(text) == "Grade 1 fatty liver."


def test_uploaded_reports_are_private_and_feed_the_draft(monkeypatch, tmp_path):
    from app.api import clinical_ai, documents

    monkeypatch.setattr(documents, "DOCUMENT_DIR", tmp_path)
    monkeypatch.setattr(clinical_ai.llm, "chat", lambda messages, **_: json.dumps(
        {field: "" for field in ("chief_complaint", "history_present_illness", "medical_history", "clinical_findings",
                                 "diagnosis", "medications", "treatment_plan", "advice", "follow_up")}))
    owner, other = account("docs-owner@example.com"), account("docs-other@example.com")
    patient = client.post("/api/patients", headers=owner, json={"full_name": "Report Patient", "date_of_birth": "1980-05-01"}).json()
    url = f"/api/patients/{patient['id']}/documents"
    report = {"file": ("blood.txt", b"HbA1c 7.2 % 4.0 - 5.6")}
    assert client.post(url, headers=other, files=report).status_code == 404
    assert client.post(url, headers=owner, files={"file": ("a.exe", b"x")}).status_code == 415
    saved = client.post(url, headers=owner, files=report, data={"category": "Blood report"})
    assert saved.status_code == 201 and saved.json()["abnormal"] == ["HbA1c 7.2 % 4.0 - 5.6 [high]"]
    document = saved.json()["id"]
    assert len(client.get(f"/api/patients/{patient['id']}", headers=owner).json()["documents"]) == 1
    draft = client.post("/api/ai/reports/draft", headers=owner, json={"patient_id": patient["id"], "transcript": "Hello."}).json()
    assert "HbA1c 7.2" in draft["clinical_findings"] and draft["report_sources"] == ["blood.txt"]
    assert client.get(f"/api/documents/{document}/file", headers=other).status_code == 404
    assert client.delete(f"/api/documents/{document}", headers=other).status_code == 404
    assert client.get(f"/api/documents/{document}/file", headers=owner).content == b"HbA1c 7.2 % 4.0 - 5.6"
    assert client.delete(f"/api/documents/{document}", headers=owner).status_code == 204
    assert not list(tmp_path.iterdir())


def test_no_identifier_reaches_the_model(monkeypatch):
    from app.api import clinical_ai

    sent = []
    blank = {field: "" for field in ("chief_complaint", "history_present_illness", "medical_history", "clinical_findings",
                                     "diagnosis", "medications", "treatment_plan", "advice", "follow_up")}

    def fake_generate(prompt, *, json_mode=False, schema=None):
        sent.append(prompt)
        return json.dumps({"overview": "[PATIENT] is stable.", "conditions": [], "timeline": [], "observations": []})

    def fake_chat(messages, **_):
        sent.append(json.dumps(messages))
        return json.dumps({**blank, "advice": "Call [PHONE_1] if unwell."})

    def fake_stream(messages):
        sent.append(json.dumps(messages))
        return iter(["Seen: [PAT", "IENT]."])

    monkeypatch.setattr(clinical_ai.llm, "generate", fake_generate)
    monkeypatch.setattr(clinical_ai.llm, "chat", fake_chat)
    monkeypatch.setattr(clinical_ai.llm, "chat_stream", fake_stream)
    owner = account("mask-owner@example.com")
    patient = client.post("/api/patients", headers=owner, json={
        "full_name": "Ishani Deshpande", "date_of_birth": "1981-07-14", "phone": "+91 98220 11223",
        "email": "ishani.d@example.com", "emergency_contact": "Rahul Deshpande, 99887 76655",
    }).json()
    secrets = ("Ishani", "Deshpande", "98220", "ishani.d@", "99887", "Rahul", "1981-07-14", patient["patient_code"], "4321 8765 2109")
    words = "Ishani said her number is 9822011223, mail ishani.d@example.com, Aadhaar 4321 8765 2109. Rahul Deshpande came too."
    client.post("/api/reports", headers=owner, json={"patient_id": patient["id"], "history_present_illness": words})
    pid = patient["id"]

    summary = client.post(f"/api/ai/patients/{pid}/summary", headers=owner).json()
    assert summary["summary"]["overview"] == "Ishani Deshpande is stable."
    chat = client.post(f"/api/ai/patients/{pid}/assistant", headers=owner,
                       json={"question": "What is Ishani's number 98220 11223?",
                             "history": [{"question": "Who came?", "answer": "Rahul Deshpande."}]})
    assert chat.text == "Seen: Ishani Deshpande."
    draft = client.post("/api/ai/reports/draft", headers=owner, json={"patient_id": pid, "transcript": words}).json()
    assert draft["masked"] >= 4 and "[PHONE_1]" not in draft["advice"]
    preview = client.post("/api/ai/redact", headers=owner, json={"patient_id": pid, "text": words}).json()

    assert len(sent) == 3
    for text in [*sent, preview["masked"]]:
        assert not [secret for secret in secrets if secret in text]
    other = account("mask-other@example.com")
    assert client.post("/api/ai/redact", headers=other, json={"patient_id": pid, "text": words}).status_code == 404
    assert client.get(f"/api/ai/patients/{pid}/suggested-questions", headers=other).status_code == 404
    assert client.get(f"/api/ai/patients/{pid}/suggested-questions", headers=owner).json()["questions"][0] == "Summarise patient history"


def test_nothing_is_sent_when_masking_is_unavailable(monkeypatch):
    from app.ai import presidio_service
    from app.api import clinical_ai

    def broken():
        raise presidio_service.RedactionUnavailable("masking unavailable")

    sent = []
    monkeypatch.setattr(presidio_service, "_analyzer", broken)
    for name in ("generate", "chat", "chat_stream"):
        monkeypatch.setattr(clinical_ai.llm, name, lambda *a, **k: sent.append(1))
    owner = account("mask-broken@example.com")
    pid = client.post("/api/patients", headers=owner, json={"full_name": "Fail Closed", "date_of_birth": "1980-01-01"}).json()["id"]
    client.post("/api/reports", headers=owner, json={"patient_id": pid, "diagnosis": "Synthetic"})
    assert client.post(f"/api/ai/patients/{pid}/summary", headers=owner).status_code == 503
    assert client.post(f"/api/ai/patients/{pid}/assistant", headers=owner, json={"question": "Allergies?"}).status_code == 503
    assert client.post("/api/ai/reports/draft", headers=owner, json={"patient_id": pid, "transcript": "Hello."}).status_code == 503
    assert not sent

