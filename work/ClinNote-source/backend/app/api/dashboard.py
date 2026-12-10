from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database.session import get_db
from app.models.entities import Doctor, Patient, Consultation, Appointment, ClinicalReport
from app.core.deps import current_doctor

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

@router.get("")
def dashboard(doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    today = datetime.now(timezone.utc).date()
    base = db.query(Consultation).filter(Consultation.doctor_id == doctor.id)
    recent = db.query(Consultation).filter_by(doctor_id=doctor.id).order_by(Consultation.consulted_at.desc()).limit(6).all()
    upcoming = db.query(Appointment).filter(Appointment.doctor_id == doctor.id, Appointment.starts_at >= datetime.now(timezone.utc), Appointment.starts_at <= datetime.now(timezone.utc)+timedelta(days=14)).order_by(Appointment.starts_at).limit(5).all()
    return {
      "total_patients": db.query(Patient).filter_by(doctor_id=doctor.id).count(),
      "patients_treated_today": db.query(func.count(func.distinct(Consultation.patient_id))).filter(Consultation.doctor_id == doctor.id, func.date(Consultation.consulted_at) == today).scalar() or 0,
      "total_consultations": base.count(), "pending_consultations": base.filter(Consultation.status == "pending").count(),
      "completed_consultations": base.filter(Consultation.status == "completed").count(),
      "recent_activity": [{"id": c.id, "patient_id": c.patient_id, "patient": {"full_name": c.patient.full_name}, "consulted_at": c.consulted_at, "status": c.status} for c in recent],
      "upcoming_appointments": [{"id": a.id, "patient_id": a.patient_id, "patient": {"full_name": a.patient.full_name}, "starts_at": a.starts_at, "reason": a.reason, "status": a.status} for a in upcoming],
      "report_counts": {"draft": db.query(ClinicalReport).filter_by(doctor_id=doctor.id, status="draft").count(), "finalised": db.query(ClinicalReport).filter_by(doctor_id=doctor.id, status="finalised").count()}
    }
