from collections import defaultdict
from datetime import date, timezone
from threading import Lock

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.ai.clinical_assistant import build_messages, trend_answer
from app.ai.llm_service import LocalAIUnavailable, LocalLLMService
from app.ai.presidio_service import REDACTION_VERSION, RedactionUnavailable, Redactor
from app.ai.suggestions import suggest_questions
from app.ai.patient_summary import SummaryContent, build_record, generate_summary, has_enough_to_summarise, record_hash, unverified_figures
from app.ai.report_generator import ReportGenerator, draft_warnings
from app.core.config import settings
from app.core.deps import current_doctor
from app.database.session import get_db
from app.models.entities import Consultation, Doctor, PatientSummary, now
from app.services.access import owned_patient
from app.services.audit import record
from app.services.documents import draft_findings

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


def call_local_ai(action):
    try:
        return action()
    except (LocalAIUnavailable, RedactionUnavailable) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


def redactor_for(patient, doctor) -> Redactor:
    """Every piece of patient text goes through one of these before it reaches the model."""
    terms = [m.name for m in patient.medications] + [a.substance for a in patient.allergies]
    terms += [h.title for h in patient.histories] + [r.diagnosis for r in patient.reports if r.diagnosis]
    return Redactor(patient, doctor, terms)


def masked_summary(redactor: Redactor, record_text: str) -> SummaryContent:
    content = generate_summary(llm, redactor.mask(record_text))
    content.overview = redactor.restore(content.overview)
    content.observations = [redactor.restore(item) for item in content.observations]
    for item in content.conditions:
        item.name, item.status = redactor.restore(item.name), redactor.restore(item.status)
    for item in content.timeline:
        item.event = redactor.restore(item.event)
    return content


class RedactIn(BaseModel):
    patient_id: int
    text: str = Field(min_length=1, max_length=50000)


@router.post("/redact")
def preview_redaction(data: RedactIn, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    """What the model would be given in place of this text."""
    redactor = redactor_for(owned_patient(db, doctor.id, data.patient_id), doctor)
    masked = call_local_ai(lambda: redactor.mask(data.text))
    return {"masked": masked, "count": redactor.count}


@router.get("/patients/{patient_id}/suggested-questions")
def suggested_questions(patient_id: int, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    return {"questions": suggest_questions(owned_patient(db, doctor.id, patient_id), date.today())}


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

    digest = record_hash(record_text, f"{settings.ollama_model}/mask{REDACTION_VERSION}")
    with summary_locks[patient.id]:
        cached = db.get(PatientSummary, patient.id, populate_existing=True)
        if refresh or not cached or cached.record_hash != digest:
            redactor = redactor_for(patient, doctor)
            content = call_local_ai(lambda: masked_summary(redactor, record_text))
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
    if computed := trend_answer(patient, data.question):
        record(db, doctor.id, "patient.ai_question_asked", "patient", patient.id)
        db.commit()
        return StreamingResponse(iter([computed]), media_type="text/plain; charset=utf-8")
    history = [(turn.question, turn.answer) for turn in data.history]
    messages = build_messages(patient, history, data.question, date.today())
    redactor = redactor_for(patient, doctor)

    def ask():
        masked = [{**message, "content": redactor.mask(message["content"])} for message in messages]
        return redactor.restore_stream(llm.chat_stream(masked))

    answer = call_local_ai(ask)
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
    allergens = [item.substance for item in patient.allergies]
    known_names = ", ".join([item.name for item in patient.medications] + allergens)
    redactor = redactor_for(patient, doctor)
    draft = call_local_ai(lambda: report_generator.generate(redactor.mask(data.transcript), known_names))
    for name, value in draft.model_dump().items():
        setattr(draft, name, redactor.restore(value))
    record(db, doctor.id, "report.ai_draft_generated", "patient", patient.id)
    db.commit()
    # Checked against the transcript before report results, which come from files, are added.
    warnings = draft_warnings(draft, data.transcript, allergens)
    from_reports, sources = draft_findings(patient)
    if from_reports:
        draft.clinical_findings = f"{draft.clinical_findings}\n{from_reports}".strip()
    return {**draft.model_dump(), "warnings": warnings, "report_sources": sources, "masked": redactor.count}
