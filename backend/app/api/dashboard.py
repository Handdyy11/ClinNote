from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import current_doctor
from app.database.session import get_db
from app.models.entities import (
    Appointment,
    ClinicalReport,
    Consultation,
    Doctor,
    MedicalHistory,
    Patient,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

ESTIMATED_COMPLETED_VISIT_FEE = 750
ESTIMATED_PENDING_VISIT_FEE = 500


@router.get("")
def dashboard(
    doctor: Doctor = Depends(current_doctor),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    today = now.date()
    week_start = today - timedelta(days=6)

    consultations = db.query(Consultation).filter_by(doctor_id=doctor.id)
    completed = consultations.filter(Consultation.status == "completed")
    completed_today = completed.filter(
        func.date(Consultation.consulted_at) == today
    ).count()
    completed_this_week = completed.filter(
        func.date(Consultation.consulted_at) >= week_start,
        func.date(Consultation.consulted_at) <= today,
    ).count()
    completed_total = completed.count()

    pending_appointments_query = db.query(Appointment).filter(
        Appointment.doctor_id == doctor.id,
        Appointment.status.in_(("scheduled", "pending")),
        Appointment.starts_at >= now,
    )
    pending_appointments = pending_appointments_query.count()

    today_appointments = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor.id,
            func.date(Appointment.starts_at) == today,
        )
        .order_by(Appointment.starts_at)
        .all()
    )
    recent_consultations = (
        consultations.order_by(Consultation.consulted_at.desc()).limit(8).all()
    )
    recent_patients = []
    for consultation in recent_consultations:
        patient = consultation.patient
        latest_history = max(
            patient.histories,
            key=lambda item: item.recorded_at,
            default=None,
        )
        recent_patients.append(
            {
                "id": patient.id,
                "patient_code": patient.patient_code,
                "full_name": patient.full_name,
                "condition": latest_history.title if latest_history else "—",
                "last_updated": consultation.consulted_at,
            }
        )

    upcoming = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor.id,
            Appointment.starts_at >= now,
            Appointment.starts_at <= now + timedelta(days=14),
        )
        .order_by(Appointment.starts_at)
        .limit(5)
        .all()
    )

    return {
        "total_patients": db.query(Patient).filter_by(doctor_id=doctor.id).count(),
        "patients_treated_today": completed_today,
        "treated_this_week": completed_this_week,
        "completed_consultations": completed_total,
        "total_consultations": consultations.count(),
        "pending_consultations": consultations.filter(
            Consultation.status == "pending"
        ).count(),
        "pending_appointments": pending_appointments,
        "today_appointments": [
            {
                "id": appointment.id,
                "patient_id": appointment.patient_id,
                "patient_code": appointment.patient.patient_code,
                "patient_name": appointment.patient.full_name,
                "starts_at": appointment.starts_at,
                "reason": appointment.reason,
                "status": appointment.status,
            }
            for appointment in today_appointments
        ],
        "recent_activity": [
            {
                "id": consultation.id,
                "patient_id": consultation.patient_id,
                "patient": {"full_name": consultation.patient.full_name},
                "consulted_at": consultation.consulted_at,
                "status": consultation.status,
            }
            for consultation in recent_consultations[:6]
        ],
        "recent_patients": recent_patients,
        "upcoming_appointments": [
            {
                "id": appointment.id,
                "patient_id": appointment.patient_id,
                "patient": {"full_name": appointment.patient.full_name},
                "starts_at": appointment.starts_at,
                "reason": appointment.reason,
                "status": appointment.status,
            }
            for appointment in upcoming
        ],
        "income_report": {
            "completed_amount": completed_total * ESTIMATED_COMPLETED_VISIT_FEE,
            "pending_amount": pending_appointments * ESTIMATED_PENDING_VISIT_FEE,
            "currency": "INR",
            "is_estimate": True,
        },
        "report_counts": {
            "draft": db.query(ClinicalReport)
            .filter_by(doctor_id=doctor.id, status="draft")
            .count(),
            "finalised": db.query(ClinicalReport)
            .filter_by(doctor_id=doctor.id, status="finalised")
            .count(),
        },
    }
