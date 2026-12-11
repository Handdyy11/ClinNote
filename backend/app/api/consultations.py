from uuid import uuid4
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import Doctor, Patient, Consultation, Transcript
from app.schemas.dto import ConsultationIn, TranscriptIn, ConsultationUpdate
from app.core.deps import current_doctor
from app.core.config import settings
from app.ai.whisper_service import WhisperService, WhisperUnavailable
from app.services.access import owned_patient
from app.services.audit import record

router = APIRouter(prefix="/consultations", tags=["Consultations"])
whisper = WhisperService()
MAX_MEDIA_SIZE = 100 * 1024 * 1024
SUPPORTED_MEDIA = {
    ".wav", ".mp3", ".m4a", ".webm", ".ogg", ".mp4", ".aac", ".flac",
    ".mov", ".mkv", ".avi", ".m4v",
}

def view(c):
    return {"id": c.id, "patient_id": c.patient_id, "patient": {"full_name": c.patient.full_name, "patient_code": c.patient.patient_code},
      "doctor_id": c.doctor_id, "consulted_at": c.consulted_at, "status": c.status, "notes": c.notes,
      "audio_filename": c.audio_filename, "transcript": ({"text": c.transcript.text, "source": c.transcript.source} if c.transcript else None)}

@router.get("")
def list_consultations(doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    return [view(c) for c in db.query(Consultation).filter_by(doctor_id=doctor.id).order_by(Consultation.consulted_at.desc()).all()]

@router.post("", status_code=201)
def create_consultation(data: ConsultationIn, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    owned_patient(db, doctor.id, data.patient_id)
    c = Consultation(**data.model_dump(exclude={"consulted_at"}), consulted_at=data.consulted_at or datetime.now(timezone.utc), doctor_id=doctor.id)
    db.add(c); db.flush(); record(db, doctor.id, "consultation.created", "consultation", c.id); db.commit(); db.refresh(c); return view(c)

@router.get("/{consultation_id}")
def get_consultation(consultation_id: int, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    c = db.query(Consultation).filter_by(id=consultation_id, doctor_id=doctor.id).first()
    if not c: raise HTTPException(404, "Consultation not found")
    return view(c)

@router.patch("/{consultation_id}")
def update_consultation(consultation_id: int, data: ConsultationUpdate, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    c = db.query(Consultation).filter_by(id=consultation_id, doctor_id=doctor.id).first()
    if not c: raise HTTPException(404, "Consultation not found")
    if c.status == "completed": raise HTTPException(409, "Completed consultations are read-only")
    changes = data.model_dump(exclude_unset=True)
    if "status" in changes and changes["status"] not in {"pending", "completed", "cancelled"}: raise HTTPException(422, "Invalid consultation status")
    for key, value in changes.items(): setattr(c, key, value)
    record(db, doctor.id, "consultation.updated", "consultation", c.id); db.commit(); db.refresh(c); return view(c)

@router.put("/{consultation_id}/transcript")
def save_transcript(consultation_id: int, data: TranscriptIn, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    c = db.query(Consultation).filter_by(id=consultation_id, doctor_id=doctor.id).first()
    if not c: raise HTTPException(404, "Consultation not found")
    if c.status == "completed": raise HTTPException(409, "Completed consultations are read-only")
    if c.transcript:
        c.transcript.text = data.text
        c.transcript.source = "manual"
    else: c.transcript = Transcript(text=data.text, source="manual")
    db.commit(); db.refresh(c); return {"text": c.transcript.text, "source": c.transcript.source}

@router.post("/{consultation_id}/audio", status_code=201)
async def upload_audio(consultation_id: int, audio: UploadFile = File(...), doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    c = db.query(Consultation).filter_by(id=consultation_id, doctor_id=doctor.id).first()
    if not c: raise HTTPException(404, "Consultation not found")
    if c.status == "completed": raise HTTPException(409, "Completed consultations are read-only")
    suffix = Path(audio.filename or "audio.bin").suffix.lower()
    if suffix not in SUPPORTED_MEDIA: raise HTTPException(415, "Unsupported audio or video format")
    folder = Path("data/audio"); folder.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid4().hex}{suffix}"
    target = folder / stored
    size = 0
    try:
        with target.open("wb") as output:
            while chunk := await audio.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_MEDIA_SIZE:
                    raise HTTPException(413, "Audio or video must be 100 MB or smaller")
                output.write(chunk)
    except HTTPException:
        target.unlink(missing_ok=True)
        raise
    if c.audio_filename:
        (folder / Path(c.audio_filename).name).unlink(missing_ok=True)
    c.audio_filename = stored
    record(db, doctor.id, "consultation.media_uploaded", "consultation", c.id)
    db.commit()
    return {"status": "stored_locally", "filename": stored}


@router.post("/{consultation_id}/transcribe")
def transcribe_audio(
    consultation_id: int,
    doctor: Doctor = Depends(current_doctor),
    db: Session = Depends(get_db),
):
    c = db.query(Consultation).filter_by(
        id=consultation_id,
        doctor_id=doctor.id,
    ).first()
    if not c:
        raise HTTPException(404, "Consultation not found")
    if c.status == "completed":
        raise HTTPException(409, "Completed consultations are read-only")
    if not c.audio_filename:
        raise HTTPException(409, "Upload an audio or video recording first")

    media_path = Path("data/audio") / Path(c.audio_filename).name
    if not media_path.is_file():
        raise HTTPException(404, "The locally stored recording could not be found")
    names = [item.name for item in c.patient.medications] + [item.substance for item in c.patient.allergies]
    # Written as example doses: describing the units in words made Whisper write "micrograms" as "mg".
    vocabulary = "Doses: 500 mg, 1000 mcg."
    if names:
        vocabulary += f" Medicines: {', '.join(names)}."
    try:
        text = whisper.transcribe(str(media_path), settings.whisper_model, vocabulary)
    except WhisperUnavailable as exc:
        raise HTTPException(503, detail=str(exc)) from exc
    except ValueError as exc:
        # Silent or damaged audio cannot succeed on a retry, so it is not kept.
        if not settings.keep_audio:
            c.audio_filename = None
            db.commit()
            media_path.unlink(missing_ok=True)
        raise HTTPException(422, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(
            503,
            detail="Could not load the local Whisper model. Download the configured model and retry.",
        ) from exc

    if c.transcript:
        # Without stored audio, a new recording is a further part of the same visit.
        c.transcript.text = text if settings.keep_audio else f"{c.transcript.text}\n\n{text}"
        c.transcript.source = "faster-whisper"
    else:
        c.transcript = Transcript(text=text, source="faster-whisper")
    if not settings.keep_audio:
        c.audio_filename = None
    record(db, doctor.id, "consultation.transcribed_locally", "consultation", c.id)
    db.commit()
    db.refresh(c)
    # Delete only after the transcript is safely saved.
    if not settings.keep_audio:
        media_path.unlink(missing_ok=True)
    return {"text": c.transcript.text, "source": c.transcript.source, "audio_deleted": not settings.keep_audio}
