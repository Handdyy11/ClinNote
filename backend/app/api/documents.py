from datetime import date, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.ai.document_reader import SUPPORTED_DOCUMENTS, DocumentUnreadable, extract_text
from app.core.deps import current_doctor
from app.database.session import get_db
from app.models.entities import Doctor, PatientDocument
from app.services.access import owned_patient
from app.services.audit import record
from app.services.documents import findings

router = APIRouter(tags=["Uploaded reports"])
DOCUMENT_DIR = Path("data/documents")
MAX_DOCUMENT_SIZE = 15 * 1024 * 1024
CATEGORIES = ("Blood report", "Urine report", "Imaging report", "Prescription", "Discharge summary", "Other report")


def view(document: PatientDocument) -> dict:
    return {
        "id": document.id,
        "category": document.category,
        "title": document.title,
        "report_date": document.report_date,
        "uploaded_at": document.uploaded_at.replace(tzinfo=timezone.utc),
        "readable": bool(document.text),
        "note": document.note,
        **findings(document),
    }


def owned_document(db: Session, doctor_id: int, document_id: int) -> PatientDocument:
    document = db.query(PatientDocument).filter_by(id=document_id, doctor_id=doctor_id).first()
    if not document:
        raise HTTPException(404, "Report not found")
    return document


@router.post("/patients/{patient_id}/documents", status_code=201)
def upload_document(
    patient_id: int,
    file: UploadFile = File(...),
    category: str = Form("Other report"),
    report_date: date | None = Form(None),
    doctor: Doctor = Depends(current_doctor),
    db: Session = Depends(get_db),
):
    patient = owned_patient(db, doctor.id, patient_id)
    title = Path(file.filename or "report").name[:200]
    suffix = Path(title).suffix.lower()
    if suffix not in SUPPORTED_DOCUMENTS:
        raise HTTPException(415, "Upload a PDF, photo (JPG or PNG), Word (.docx) or text file.")
    if category not in CATEGORIES:
        raise HTTPException(422, "Unknown report type")
    content = file.file.read(MAX_DOCUMENT_SIZE + 1)
    if len(content) > MAX_DOCUMENT_SIZE:
        raise HTTPException(413, "The file is larger than 15 MB.")
    if not content:
        raise HTTPException(422, "The file is empty.")

    DOCUMENT_DIR.mkdir(parents=True, exist_ok=True)
    stored = DOCUMENT_DIR / f"{uuid4().hex}{suffix}"
    stored.write_bytes(content)
    text, note = "", None
    try:
        text = extract_text(stored)
    except DocumentUnreadable as exc:
        # The file is still part of the record; the doctor is told the AI cannot use it.
        note = str(exc)
    document = PatientDocument(
        patient_id=patient.id, doctor_id=doctor.id, category=category, title=title,
        stored_name=stored.name, report_date=report_date or date.today(), text=text, note=note,
    )
    try:
        db.add(document)
        db.flush()
        record(db, doctor.id, "document.uploaded", "patient", patient.id)
        db.commit()
    except Exception:
        stored.unlink(missing_ok=True)
        raise
    db.refresh(document)
    return view(document)


@router.get("/documents/{document_id}/file")
def download_document(document_id: int, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    document = owned_document(db, doctor.id, document_id)
    path = DOCUMENT_DIR / document.stored_name
    if not path.is_file():
        raise HTTPException(404, "The stored file is missing on this computer.")
    record(db, doctor.id, "document.opened", "patient", document.patient_id)
    db.commit()
    return FileResponse(path, filename=document.title)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    document = owned_document(db, doctor.id, document_id)
    path = DOCUMENT_DIR / document.stored_name
    record(db, doctor.id, "document.deleted", "patient", document.patient_id)
    db.delete(document)
    db.commit()
    path.unlink(missing_ok=True)
