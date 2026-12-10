from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models.entities import Patient

def owned_patient(db: Session, doctor_id: int, patient_id: int) -> Patient:
    patient = db.query(Patient).filter(Patient.id == patient_id, Patient.doctor_id == doctor_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient
