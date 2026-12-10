from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from io import BytesIO
from app.database.session import get_db
from app.models.entities import Doctor, ClinicalReport
from app.schemas.dto import ReportIn, ReportUpdate, ReportOut
from app.core.deps import current_doctor
from app.services.access import owned_patient
from app.services.audit import record

router = APIRouter(prefix="/reports", tags=["Clinical reports"])

@router.get("")
def list_reports(doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    return db.query(ClinicalReport).filter_by(doctor_id=doctor.id).order_by(ClinicalReport.updated_at.desc()).all()

@router.post("", response_model=ReportOut, status_code=201)
def create_report(data: ReportIn, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    owned_patient(db, doctor.id, data.patient_id)
    if data.consultation_id is not None:
        from app.models.entities import Consultation
        consultation = db.query(Consultation).filter_by(id=data.consultation_id, doctor_id=doctor.id, patient_id=data.patient_id).first()
        if not consultation: raise HTTPException(404, "Consultation not found for this patient")
    report = ClinicalReport(**data.model_dump(), doctor_id=doctor.id)
    db.add(report); db.flush(); record(db, doctor.id, "report.created", "report", report.id); db.commit(); db.refresh(report); return report

def get_owned(db, doctor_id, report_id):
    report = db.query(ClinicalReport).filter_by(id=report_id, doctor_id=doctor_id).first()
    if not report: raise HTTPException(404, "Report not found")
    return report

@router.get("/{report_id}", response_model=ReportOut)
def get_report(report_id: int, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    return get_owned(db, doctor.id, report_id)

@router.patch("/{report_id}", response_model=ReportOut)
def update_report(report_id: int, data: ReportUpdate, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    report = get_owned(db, doctor.id, report_id)
    if report.status != "draft": raise HTTPException(409, "Finalised reports are read-only; create an amendment")
    for key, value in data.model_dump(exclude_unset=True).items(): setattr(report, key, value)
    record(db, doctor.id, "report.updated", "report", report.id); db.commit(); db.refresh(report); return report

@router.post("/{report_id}/finalise", response_model=ReportOut)
def finalise_report(report_id: int, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    report = get_owned(db, doctor.id, report_id)
    if report.status != "draft": raise HTTPException(409, "Only draft reports can be finalised")
    report.status = "finalised"; report.finalised_at = datetime.now(timezone.utc)
    record(db, doctor.id, "report.finalised", "report", report.id); db.commit(); db.refresh(report); return report

@router.post("/{report_id}/amend", response_model=ReportOut, status_code=201)
def amend_report(report_id: int, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    original = get_owned(db, doctor.id, report_id)
    if original.status != "finalised": raise HTTPException(409, "Only finalised reports can be amended")
    fields = ["chief_complaint", "history_present_illness", "medical_history", "clinical_findings", "diagnosis", "medications", "treatment_plan", "advice", "follow_up"]
    report = ClinicalReport(patient_id=original.patient_id, doctor_id=doctor.id, consultation_id=original.consultation_id,
        amended_from_id=original.id, status="draft", **{field: getattr(original, field) for field in fields})
    db.add(report); db.flush(); record(db, doctor.id, "report.amendment_created", "report", report.id); db.commit(); db.refresh(report); return report

@router.get("/{report_id}/pdf")
def export_pdf(report_id: int, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    report = get_owned(db, doctor.id, report_id)
    patient = owned_patient(db, doctor.id, report.patient_id)
    buffer = BytesIO(); pdf = canvas.Canvas(buffer, pagesize=letter)
    pdf.setTitle("ClinNote Clinical Report")
    pdf.setFont("Helvetica-Bold", 16); pdf.drawString(54, 748, "Clinical Report")
    pdf.setFont("Helvetica", 10); pdf.drawString(54, 726, f"Patient: {patient.full_name} ({patient.patient_code})")
    pdf.drawString(54, 711, f"Status: {report.status.title()} | Created: {report.created_at:%Y-%m-%d}")
    sections = [("Chief complaint", report.chief_complaint), ("History of present illness", report.history_present_illness), ("Medical history", report.medical_history), ("Clinical findings", report.clinical_findings), ("Diagnosis", report.diagnosis), ("Medications", report.medications), ("Treatment plan", report.treatment_plan), ("Advice", report.advice), ("Follow-up", report.follow_up)]
    y = 680
    for title, value in sections:
        pdf.setFont("Helvetica-Bold", 10); pdf.drawString(54, y, title); y -= 14
        pdf.setFont("Helvetica", 10)
        for line in (value or "—").splitlines() or ["—"]:
            if y < 60: pdf.showPage(); y = 748
            pdf.drawString(60, y, line[:110]); y -= 13
        y -= 8
    pdf.save()
    return Response(buffer.getvalue(), media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename=clinnote-report-{report.id}.pdf"})
