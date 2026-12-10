from uuid import uuid4
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import Doctor, Patient, Consultation, Transcript
from app.schemas.dto import ConsultationIn, TranscriptIn, ConsultationUpdate
from app.core.deps import current_doctor
from app.services.access import owned_patient
from app.services.audit import record

router = APIRouter(prefix="/consultations", tags=["Consultations"])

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
    if c.transcript: c.transcript.text = data.text
    else: c.transcript = Transcript(text=data.text, source="manual")
    db.commit(); db.refresh(c); return {"text": c.transcript.text, "source": c.transcript.source}

@router.post("/{consultation_id}/audio", status_code=201)
async def upload_audio(consultation_id: int, audio: UploadFile = File(...), doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    c = db.query(Consultation).filter_by(id=consultation_id, doctor_id=doctor.id).first()
    if not c: raise HTTPException(404, "Consultation not found")
    if c.status == "completed": raise HTTPException(409, "Completed consultations are read-only")
    suffix = Path(audio.filename or "audio.bin").suffix.lower()
    if suffix not in {".wav", ".mp3", ".m4a", ".webm", ".ogg", ".mp4"}: raise HTTPException(415, "Unsupported audio format")
    content = await audio.read(25 * 1024 * 1024 + 1)
    if len(content) > 25 * 1024 * 1024: raise HTTPException(413, "Audio must be 25 MB or smaller")
    folder = Path("data/audio"); folder.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid4().hex}{suffix}"; (folder / stored).write_bytes(content); c.audio_filename = stored
    record(db, doctor.id, "consultation.audio_uploaded", "consultation", c.id); db.commit()
    return {"status": "stored_locally", "transcription": "unavailable", "message": "Audio is stored locally. Whisper is not connected; no transcript was generated."}
