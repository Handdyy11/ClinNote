from uuid import uuid4
from sqlalchemy import or_
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import Doctor, Patient, Allergy, MedicalHistory, Consultation, ClinicalReport, Medication, Appointment
from app.schemas.dto import PatientIn, PatientOut, AllergyIn, HistoryIn, MedicationIn, AppointmentIn
from app.core.deps import current_doctor
from app.services.access import owned_patient
from app.services.audit import record
from app.api.documents import view as document_view

router = APIRouter(prefix="/patients", tags=["Patients"])

@router.get("", response_model=list[PatientOut])
def list_patients(q: str | None = Query(default=None, max_length=100), doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    query = db.query(Patient).filter(Patient.doctor_id == doctor.id)
    if q: query = query.filter(or_(Patient.full_name.ilike(f"%{q}%"), Patient.patient_code.ilike(f"%{q}%")))
    return query.order_by(Patient.full_name).all()

@router.post("", response_model=PatientOut, status_code=201)
def create_patient(data: PatientIn, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    patient = Patient(**data.model_dump(), doctor_id=doctor.id, patient_code=f"CN-{uuid4().hex[:8].upper()}")
    db.add(patient); db.flush(); record(db, doctor.id, "patient.created", "patient", patient.id); db.commit(); db.refresh(patient); return patient

@router.get("/{patient_id}")
def patient_workspace(patient_id: int, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    patient = owned_patient(db, doctor.id, patient_id)
    record(db, doctor.id, "patient.viewed", "patient", patient.id); db.commit()
    return {"patient": PatientOut.model_validate(patient), "allergies": patient.allergies, "history": patient.histories,
      "medications": patient.medications, "reports": patient.reports,
      "documents": [document_view(d) for d in sorted(patient.documents, key=lambda d: (d.report_date, d.id), reverse=True)],
      # Transcripts are a lazy relationship, so they have to be included explicitly.
      "consultations": [{"id": c.id, "consulted_at": c.consulted_at, "status": c.status, "notes": c.notes, "audio_filename": c.audio_filename,
        "transcript": {"text": c.transcript.text, "source": c.transcript.source} if c.transcript else None} for c in patient.consultations]}

@router.patch("/{patient_id}", response_model=PatientOut)
def update_patient(patient_id: int, data: PatientIn, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    patient = owned_patient(db, doctor.id, patient_id)
    for key, value in data.model_dump().items(): setattr(patient, key, value)
    record(db, doctor.id, "patient.updated", "patient", patient.id); db.commit(); db.refresh(patient); return patient

@router.post("/{patient_id}/allergies", status_code=201)
def add_allergy(patient_id: int, data: AllergyIn, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    patient = owned_patient(db, doctor.id, patient_id); item = Allergy(patient_id=patient.id, **data.model_dump())
    db.add(item); record(db, doctor.id, "allergy.created", "patient", patient.id); db.commit(); db.refresh(item); return item

@router.post("/{patient_id}/history", status_code=201)
def add_history(patient_id: int, data: HistoryIn, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    patient = owned_patient(db, doctor.id, patient_id); item = MedicalHistory(patient_id=patient.id, **data.model_dump())
    db.add(item); record(db, doctor.id, "history.created", "patient", patient.id); db.commit(); db.refresh(item); return item

@router.get("/{patient_id}/consultations")
def consultations(patient_id: int, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    owned_patient(db, doctor.id, patient_id)
    return db.query(Consultation).filter_by(patient_id=patient_id, doctor_id=doctor.id).order_by(Consultation.consulted_at.desc()).all()

@router.post("/{patient_id}/medications", status_code=201)
def add_medication(patient_id: int, data: MedicationIn, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    owned_patient(db, doctor.id, patient_id); item = Medication(patient_id=patient_id, **data.model_dump())
    db.add(item); record(db, doctor.id, "medication.created", "patient", patient_id); db.commit(); db.refresh(item); return item

@router.post("/{patient_id}/appointments", status_code=201)
def add_appointment(patient_id: int, data: AppointmentIn, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    owned_patient(db, doctor.id, patient_id)
    if data.patient_id != patient_id: raise HTTPException(422, "Appointment patient does not match route patient")
    item = Appointment(doctor_id=doctor.id, **data.model_dump())
    db.add(item); record(db, doctor.id, "appointment.created", "patient", patient_id); db.commit(); db.refresh(item); return item
