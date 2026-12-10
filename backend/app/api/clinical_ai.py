from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.clinical_assistant import ClinicalAssistant
from app.ai.llm_service import LocalAIUnavailable, LocalLLMService
from app.ai.report_generator import ReportGenerator
from app.core.deps import current_doctor
from app.database.session import get_db
from app.models.entities import Consultation, Doctor, Patient
from app.services.access import owned_patient
from app.services.audit import record

router = APIRouter(prefix="/ai", tags=["Local clinical AI"])
llm = LocalLLMService()
assistant = ClinicalAssistant(llm)
report_generator = ReportGenerator(llm)


class QuestionIn(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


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
    doctor: Doctor = Depends(current_doctor),
    db: Session = Depends(get_db),
):
    patient = owned_patient(db, doctor.id, patient_id)
    prompt = (
        "Summarize this patient's documented clinical history for a clinician. "
        "Organize the answer into concise sections for medical history, prior "
        "diagnoses/reports, medications, allergies, and recent visits. Include dates "
        "when present. Do not infer or add clinical recommendations; say when data "
        "is not recorded.\n\n"
        f"{patient_context(patient)}"
    )
    summary = call_local_ai(lambda: llm.generate(prompt))
    record(db, doctor.id, "patient.ai_summary_generated", "patient", patient.id)
    db.commit()
    return {"summary": summary, "source": "local_ollama"}


@router.post("/patients/{patient_id}/assistant")
def ask_patient_assistant(
    patient_id: int,
    data: QuestionIn,
    doctor: Doctor = Depends(current_doctor),
    db: Session = Depends(get_db),
):
    patient = owned_patient(db, doctor.id, patient_id)
    answer = call_local_ai(
        lambda: assistant.answer(patient_context(patient), data.question)
    )
    record(db, doctor.id, "patient.ai_question_asked", "patient", patient.id)
    db.commit()
    return {"answer": answer, "source": "local_ollama"}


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
