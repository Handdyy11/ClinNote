"""Opt-in synthetic seed data. Run with `python -m app.database.seed_demo`."""
from datetime import date, datetime, timedelta, timezone
from app.database.session import Base, engine, SessionLocal
from app.models.entities import Doctor, Patient, Allergy, MedicalHistory, Consultation, ClinicalReport, Medication, Appointment
from app.core.security import hash_password

Base.metadata.create_all(bind=engine)
db = SessionLocal()
try:
    email = "demo@clinnote.local"
    doctor = db.query(Doctor).filter_by(email=email).first()
    if not doctor:
        doctor = Doctor(name="Dr. Alex Morgan", email=email, password_hash=hash_password("Demo-ClinNote-2026!"), role="doctor", clinic_name="Harbor Family Practice", registration_number="DEMO-1001")
        db.add(doctor); db.flush()
    if db.query(Patient).filter_by(doctor_id=doctor.id).count() == 0:
        p1 = Patient(doctor_id=doctor.id, patient_code="CN-DEMO001", full_name="Jordan Lee", date_of_birth=date(1988, 4, 12), gender="Non-binary", phone="+1 555 010 1001", email="jordan@example.test", blood_group="O+", emergency_contact="Taylor Lee · sibling · +1 555 010 1002")
        p2 = Patient(doctor_id=doctor.id, patient_code="CN-DEMO002", full_name="Sam Rivera", date_of_birth=date(1975, 9, 3), gender="Female", phone="+1 555 010 2001", blood_group="A-")
        p3 = Patient(doctor_id=doctor.id, patient_code="CN-DEMO003", full_name="Casey Patel", date_of_birth=date(2001, 1, 29), gender="Male", phone="+1 555 010 3001", blood_group="B+")
        db.add_all([p1,p2,p3]); db.flush()
        db.add_all([Allergy(patient_id=p1.id, substance="Penicillin", reaction="Hives", severity="moderate"), MedicalHistory(patient_id=p1.id, category="condition", title="Seasonal allergic rhinitis", details="Synthetic example, recorded 2023"), MedicalHistory(patient_id=p2.id, category="condition", title="Hypertension", details="Synthetic example; monitoring noted"), Medication(patient_id=p2.id, name="Lisinopril", dose="10 mg", instructions="Once daily · synthetic example")])
        c = Consultation(patient_id=p1.id, doctor_id=doctor.id, consulted_at=datetime.now(timezone.utc)-timedelta(hours=2), status="pending", notes="Synthetic demo visit: reports intermittent seasonal congestion.")
        db.add(c); db.flush()
        db.add(ClinicalReport(patient_id=p1.id, doctor_id=doctor.id, consultation_id=c.id, status="draft", chief_complaint="Seasonal congestion", history_present_illness="Intermittent symptoms; synthetic demo content.", medical_history="Seasonal allergic rhinitis.", clinical_findings="Not documented.", diagnosis="Pending clinician review", treatment_plan="Draft plan for clinician review."))
        db.add(Appointment(patient_id=p2.id, doctor_id=doctor.id, starts_at=datetime.now(timezone.utc)+timedelta(days=2), reason="Blood pressure follow-up · synthetic demo", status="scheduled"))
    db.commit()
    print("Synthetic demo data is ready. Sign in as demo@clinnote.local / Demo-ClinNote-2026! and change/remove this demo account before any shared deployment.")
finally:
    db.close()
