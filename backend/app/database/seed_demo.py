"""Opt-in synthetic seed data. Run with `python -m app.database.seed_demo`."""
from datetime import date, datetime, time, timedelta, timezone

from app.database.session import Base, engine, SessionLocal
from app.models.entities import Doctor, Patient, Allergy, MedicalHistory, Consultation, ClinicalReport, Medication, Appointment
from app.core.security import hash_password

TARGET_PATIENT_COUNT = 85
DEMO_EMAIL = "demo@clinnote.example.com"
LEGACY_DEMO_EMAIL = "demo@clinnote.local"
DEMO_PASSWORD = "Demo-ClinNote-2026!"

FIRST_NAMES = (
    "Aarav", "Aanya", "Aditya", "Aditi", "Arjun", "Diya", "Ishaan", "Kavya",
    "Kabir", "Meera", "Neel", "Nisha", "Priya", "Rohan", "Riya", "Sanjay",
    "Sana", "Vikram", "Zoya", "Anaya",
)
LAST_NAMES = (
    "Sharma", "Patel", "Rao", "Mehta", "Iyer", "Desai", "Nair", "Kapoor",
    "Joshi", "Kulkarni", "Reddy", "Chavan", "Malhotra", "Bose", "Khan",
    "Pillai", "Menon", "Shah", "Verma", "Das",
)
CONDITIONS = (
    "Seasonal allergic rhinitis", "Essential hypertension", "Type 2 diabetes",
    "Mild asthma", "Migraine", "Iron deficiency", "Acid reflux",
    "Osteoarthritis", "Hypothyroidism", "Vitamin D deficiency",
    "Low back pain", "Hyperlipidemia",
)
ALLERGIES = (
    ("Pollen", "Sneezing", "mild"),
    ("Peanuts", "Rash", "moderate"),
    ("Dust mites", "Congestion", "mild"),
    ("Latex", "Skin irritation", "moderate"),
)

Base.metadata.create_all(bind=engine)
db = SessionLocal()
try:
    now = datetime.now()
    today = now.date()
    doctor = db.query(Doctor).filter_by(email=DEMO_EMAIL).first()
    if not doctor:
        doctor = db.query(Doctor).filter_by(email=LEGACY_DEMO_EMAIL).first()
        if doctor:
            doctor.email = DEMO_EMAIL
    if not doctor:
        doctor = Doctor(
            name="Dr. Ananya Deshmukh",
            email=DEMO_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
            role="doctor",
            clinic_name="Sahyadri Family Clinic",
            registration_number="DEMO-1001",
        )
        db.add(doctor); db.flush()

    demo_patient = db.query(Patient).filter_by(doctor_id=doctor.id, patient_code="CN-DEMO001").first()
    if demo_patient and demo_patient.email == "jordan@example.test":
        demo_patient.email = "jordan@example.com"

    if db.query(Patient).filter_by(doctor_id=doctor.id).count() == 0:
        p1 = Patient(doctor_id=doctor.id, patient_code="CN-DEMO001", full_name="Kiran Joshi", date_of_birth=date(1988, 4, 12), gender="Non-binary", phone="+91 90000 010 1001", email="kiran@example.com", blood_group="O+", emergency_contact="Meghana Joshi · sibling · +91 90000 010 1002")
        p2 = Patient(doctor_id=doctor.id, patient_code="CN-DEMO002", full_name="Sameera Pawar", date_of_birth=date(1975, 9, 3), gender="Female", phone="+91 90000 010 2001", blood_group="A-")
        p3 = Patient(doctor_id=doctor.id, patient_code="CN-DEMO003", full_name="Rahul Chavan", date_of_birth=date(2001, 1, 29), gender="Male", phone="+91 90000 010 3001", blood_group="B+")
        db.add_all([p1,p2,p3]); db.flush()
        db.add_all([Allergy(patient_id=p1.id, substance="Penicillin", reaction="Hives", severity="moderate"), MedicalHistory(patient_id=p1.id, category="condition", title="Seasonal allergic rhinitis", details="Synthetic example, recorded 2023"), MedicalHistory(patient_id=p2.id, category="condition", title="Hypertension", details="Synthetic example; monitoring noted"), Medication(patient_id=p2.id, name="Lisinopril", dose="10 mg", instructions="Once daily · synthetic example")])
        c = Consultation(patient_id=p1.id, doctor_id=doctor.id, consulted_at=datetime.now(timezone.utc)-timedelta(hours=2), status="pending", notes="Synthetic demo visit: reports intermittent seasonal congestion.")
        db.add(c); db.flush()
        db.add(ClinicalReport(patient_id=p1.id, doctor_id=doctor.id, consultation_id=c.id, status="draft", chief_complaint="Seasonal congestion", history_present_illness="Intermittent symptoms; synthetic demo content.", medical_history="Seasonal allergic rhinitis.", clinical_findings="Not documented.", diagnosis="Pending clinician review", treatment_plan="Draft plan for clinician review."))
        db.add(Appointment(patient_id=p2.id, doctor_id=doctor.id, starts_at=datetime.now(timezone.utc)+timedelta(days=2), reason="Blood pressure follow-up · synthetic demo", status="scheduled"))

    patients = (
        db.query(Patient)
        .filter_by(doctor_id=doctor.id)
        .order_by(Patient.patient_code)
        .all()
    )
    existing_codes = {patient.patient_code for patient in patients}
    candidate_code = 4
    while len(patients) < TARGET_PATIENT_COUNT:
        patient_code = f"CN-DEMO{candidate_code:03d}"
        if patient_code in existing_codes:
            candidate_code += 1
            continue

        index = candidate_code - 4
        first_name = FIRST_NAMES[index % len(FIRST_NAMES)]
        last_name = LAST_NAMES[(index // len(FIRST_NAMES)) % len(LAST_NAMES)]
        condition = CONDITIONS[index % len(CONDITIONS)]
        patient = Patient(
            doctor_id=doctor.id,
            patient_code=patient_code,
            full_name=f"{first_name} {last_name}",
            date_of_birth=date(
                1948 + (index * 7) % 60,
                1 + index % 12,
                1 + (index * 3) % 28,
            ),
            gender=("Female", "Male", "Non-binary", "Other")[index % 4],
            phone=f"+91 90000 02{candidate_code % 100:02d} {1000 + candidate_code:04d}",
            email=f"patient{candidate_code:03d}@example.com",
            blood_group=("A+", "A-", "B+", "B-", "AB+", "O+", "O-")[index % 7],
        )
        db.add(patient); db.flush()
        db.add(
            MedicalHistory(
                patient_id=patient.id,
                category="condition",
                title=condition,
                details="Synthetic demo record for interface testing.",
                recorded_at=now - timedelta(days=(index * 13) % 500),
            )
        )
        if index % 6 == 0:
            substance, reaction, severity = ALLERGIES[index % len(ALLERGIES)]
            db.add(
                Allergy(
                    patient_id=patient.id,
                    substance=substance,
                    reaction=reaction,
                    severity=severity,
                )
            )
        if index % 9 == 0:
            db.add(
                Medication(
                    patient_id=patient.id,
                    name=("Vitamin D", "Metformin", "Lisinopril")[index % 3],
                    dose=("1000 IU", "500 mg", "5 mg")[index % 3],
                    instructions="Synthetic demo medication.",
                )
            )
        patients.append(patient)
        existing_codes.add(patient_code)
        candidate_code += 1

    histories_for = {
        patient_id
        for (patient_id,) in (
            db.query(MedicalHistory.patient_id)
            .join(Patient)
            .filter(Patient.doctor_id == doctor.id)
            .all()
        )
    }
    for index, patient in enumerate(patients):
        if patient.id not in histories_for:
            db.add(
                MedicalHistory(
                    patient_id=patient.id,
                    category="condition",
                    title=CONDITIONS[index % len(CONDITIONS)],
                    details="Synthetic demo record for interface testing.",
                    recorded_at=now - timedelta(days=(index * 11) % 400),
                )
            )

    consultations_for = {
        patient_id
        for (patient_id,) in (
            db.query(Consultation.patient_id)
            .filter_by(doctor_id=doctor.id)
            .all()
        )
    }
    for index, patient in enumerate(patients):
        if patient.id in consultations_for:
            continue
        if 3 <= index < 17:
            consulted_at = now - timedelta(minutes=20 * (index - 2))
            status = "completed"
        elif 17 <= index < 41:
            consulted_at = now - timedelta(days=1 + (index - 17) % 6)
            status = "completed"
        elif 41 <= index < 70:
            consulted_at = now - timedelta(days=10 + (index - 41) % 60)
            status = "completed"
        elif index >= 70:
            consulted_at = now - timedelta(days=2 + (index - 70) % 14)
            status = "pending"
        else:
            consulted_at = now - timedelta(days=20 + index * 10)
            status = "completed"
        db.add(
            Consultation(
                patient_id=patient.id,
                doctor_id=doctor.id,
                consulted_at=consulted_at,
                status=status,
                notes="Synthetic demo visit for interface testing.",
            )
        )

    appointments_by_patient = {}
    for appointment in db.query(Appointment).filter_by(doctor_id=doctor.id).all():
        appointments_by_patient.setdefault(appointment.patient_id, set()).add(
            appointment.starts_at.date()
        )

    today_slots = patients[3:21]
    for index, patient in enumerate(today_slots):
        starts_at = datetime.combine(today, time(8, 30)) + timedelta(minutes=30 * index)
        patient_dates = appointments_by_patient.setdefault(patient.id, set())
        if starts_at.date() not in patient_dates:
            status = "completed" if starts_at < now else "scheduled"
            db.add(
                Appointment(
                    patient_id=patient.id,
                    doctor_id=doctor.id,
                    starts_at=starts_at,
                    reason="Routine follow-up · synthetic demo",
                    status=status,
                )
            )
            patient_dates.add(starts_at.date())

    for index, patient in enumerate(patients[21:33]):
        day_offset = 1 + index // 6
        starts_at = datetime.combine(today + timedelta(days=day_offset), time(9 + index % 6))
        patient_dates = appointments_by_patient.setdefault(patient.id, set())
        if starts_at.date() not in patient_dates:
            db.add(
                Appointment(
                    patient_id=patient.id,
                    doctor_id=doctor.id,
                    starts_at=starts_at,
                    reason="Follow-up visit · synthetic demo",
                    status="scheduled",
                )
            )
            patient_dates.add(starts_at.date())

    db.commit()
    print(
        f"Synthetic demo data is ready: {len(patients)} patients. "
        f"Sign in as {DEMO_EMAIL} / {DEMO_PASSWORD}."
    )
finally:
    db.close()
