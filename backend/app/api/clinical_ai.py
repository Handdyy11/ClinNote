from collections import defaultdict
from datetime import date, timezone
from threading import Lock

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.ai.clinical_assistant import build_messages
from app.ai.llm_service import LocalAIUnavailable, LocalLLMService
from app.ai.patient_summary import SummaryContent, build_record, generate_summary, has_enough_to_summarise, record_hash, unverified_figures
from app.ai.report_generator import ReportGenerator
from app.core.config import settings
from app.core.deps import current_doctor
from app.database.session import get_db
from app.models.entities import Consultation, Doctor, Patient, PatientSummary, now
from app.services.access import owned_patient
from app.services.audit import record

router = APIRouter(prefix="/ai", tags=["Local clinical AI"])
llm = LocalLLMService()
report_generator = ReportGenerator(llm)
# One generation per patient at a time; later requests reuse the cached result.
summary_locks: defaultdict[int, Lock] = defaultdict(Lock)


class ChatTurn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(min_length=1, max_length=8000)


class QuestionIn(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=50)


class ReportDraftIn(BaseModel):
    patient_id: int
    consultation_id: int | None = None
    transcript: str = Field(min_length=1, max_length=50000)


def patient_context(patient: Patient) -> str:
    parts = [
        f"Patient: {patient.full_name} ({patient.patient_code})",
        f"Date of birth: {patient.date_of_birth}; gender: {patient.gender}",
    ]
    parts.extend(
        f"Allergy: {item.substance}; reaction: {item.reaction or 'not recorded'}; severity: {item.severity}"
        for item in patient.allergies
    )
    parts.extend(
        f"Medical history ({item.category}): {item.title}. {item.details or ''}"
        for item in patient.histories
    )
    parts.extend(
        f"Medication: {item.name}; dose: {item.dose or 'not recorded'}; "
        f"instructions: {item.instructions or 'not recorded'}; active: {item.active}"
        for item in patient.medications
    )
    parts.extend(
        f"Consultation {item.consulted_at:%Y-%m-%d} ({item.status}): {item.notes or ''}"
        + (f" Transcript: {item.transcript.text}" if item.transcript else "")
        for item in patient.consultations
    )
    parts.extend(
        f"Clinical report ({item.updated_at:%Y-%m-%d}, {item.status}): "
        f"complaint: {item.chief_complaint}; history: {item.history_present_illness}; "
        f"diagnosis: {item.diagnosis}; medications: {item.medications}; "
        f"plan: {item.treatment_plan}"
        for item in patient.reports
    )
    return "\n".join(parts)


def call_local_ai(action):
    try:
        return action()
    except LocalAIUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/patients/{patient_id}/summary")
def summarize_patient(
    patient_id: int,
    refresh: bool = False,
    doctor: Doctor = Depends(current_doctor),
    db: Session = Depends(get_db),
):
    patient = owned_patient(db, doctor.id, patient_id)
    record_text, sources = build_record(patient)
    if not has_enough_to_summarise(patient):
        return {"summary": None, "sources": sources, "source": "local_ollama"}

    digest = record_hash(record_text, settings.ollama_model)
    with summary_locks[patient.id]:
        cached = db.get(PatientSummary, patient.id, populate_existing=True)
        if refresh or not cached or cached.record_hash != digest:
            content = call_local_ai(lambda: generate_summary(llm, record_text))
            if not cached:
                cached = PatientSummary(patient_id=patient.id)
                db.add(cached)
            cached.record_hash = digest
            cached.model = settings.ollama_model
            cached.content = content.model_dump_json()
            cached.generated_at = now()
            record(db, doctor.id, "patient.ai_summary_generated", "patient", patient.id)
            db.commit()
            db.refresh(cached)
        else:
            content = SummaryContent.model_validate_json(cached.content)

    return {
        "summary": content.model_dump(),
        "unverified_figures": unverified_figures(content, record_text),
        "sources": sources,
        "model": cached.model,
        # SQLite drops the timezone; the value is stored in UTC.
        "generated_at": cached.generated_at.replace(tzinfo=timezone.utc),
        "source": "local_ollama",
    }


@router.post("/patients/{patient_id}/assistant")
def ask_patient_assistant(
    patient_id: int,
    data: QuestionIn,
    doctor: Doctor = Depends(current_doctor),
    db: Session = Depends(get_db),
):
    patient = owned_patient(db, doctor.id, patient_id)
    history = [(turn.question, turn.answer) for turn in data.history]
    messages = build_messages(patient, history, data.question, date.today())
    answer = call_local_ai(lambda: llm.chat_stream(messages))
    record(db, doctor.id, "patient.ai_question_asked", "patient", patient.id)
    db.commit()
    return StreamingResponse(answer, media_type="text/plain; charset=utf-8")


@router.post("/reports/draft")
def generate_report_draft(
    data: ReportDraftIn,
    doctor: Doctor = Depends(current_doctor),
    db: Session = Depends(get_db),
):
    patient = owned_patient(db, doctor.id, data.patient_id)
    if data.consultation_id is not None:
        consultation = db.query(Consultation).filter_by(
            id=data.consultation_id,
            patient_id=patient.id,
            doctor_id=doctor.id,
        ).first()
        if not consultation:
            raise HTTPException(404, "Consultation not found for this patient")
    draft = call_local_ai(
        lambda: report_generator.generate(data.transcript, patient_context(patient))
    )
    record(db, doctor.id, "report.ai_draft_generated", "patient", patient.id)
    db.commit()
    return draft.model_dump()
