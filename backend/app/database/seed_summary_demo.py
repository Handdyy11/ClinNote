"""Synthetic multi-visit history that shows what the AI summary is for.

Run after seed_demo, from the backend folder: `python -m app.database.seed_summary_demo`.
It adds 18 months of reports to the demo patient Sameera Pawar. Safe to run twice.
"""
from datetime import datetime, timezone

from app.database.session import Base, engine, SessionLocal
from app.models.entities import Doctor, Patient, Allergy, MedicalHistory, Consultation, ClinicalReport, Medication

# Same account as seed_demo; importing that module would re-run the whole seed.
DEMO_EMAIL = "demo@clinnote.example.com"

REPORTS = (
    ((2025, 6, 12), dict(
        chief_complaint="Morning headaches for two weeks",
        history_present_illness="Dull occipital headache on waking. No chest pain or visual change. Father has hypertension.",
        clinical_findings="BP 156/98 on two readings. Pulse 78. Weight 82 kg.",
        diagnosis="Essential hypertension",
        medications="Lisinopril 5 mg once daily",
        treatment_plan="Start lisinopril 5 mg. Reduce salt, walk 30 minutes daily.",
        follow_up="Review blood pressure in 3 months.")),
    ((2025, 9, 18), dict(
        chief_complaint="Blood pressure review",
        history_present_illness="Headaches resolved. Taking medication regularly.",
        clinical_findings="BP 146/92. Weight 81 kg.",
        diagnosis="Essential hypertension, not yet at target",
        medications="Lisinopril 10 mg once daily",
        treatment_plan="Increase lisinopril from 5 mg to 10 mg.",
        follow_up="Review in 3 to 6 months with fasting blood sugar.")),
    ((2026, 2, 5), dict(
        chief_complaint="Tiredness and increased thirst",
        history_present_illness="Four weeks of fatigue, thirst and frequent urination.",
        clinical_findings="BP 140/88. Weight 83 kg. Fasting glucose 148 mg/dL. HbA1c 7.4%.",
        diagnosis="Type 2 diabetes mellitus (new). Essential hypertension.",
        medications="Metformin 500 mg twice daily. Lisinopril 10 mg once daily.",
        treatment_plan="Start metformin 500 mg twice daily. Dietary counselling.",
        follow_up="Repeat HbA1c in 3 months.")),
    ((2026, 5, 21), dict(
        chief_complaint="Itchy rash after antibiotic",
        history_present_illness="Developed widespread itchy rash on day 2 of amoxicillin taken for a dental infection. No breathing difficulty.",
        clinical_findings="Urticarial rash on trunk and arms. BP 138/86. HbA1c 7.0%.",
        diagnosis="Drug allergy to amoxicillin. Type 2 diabetes, improving.",
        medications="Cetirizine 10 mg for 5 days. Metformin 500 mg twice daily. Lisinopril 10 mg once daily.",
        treatment_plan="Stop amoxicillin. Record allergy.",
        advice="Avoid penicillin-group antibiotics.",
        follow_up="Diabetes review in 3 months.")),
    ((2026, 9, 10), dict(
        chief_complaint="Diabetes review with stomach upset",
        history_present_illness="Loose stools and nausea since the last two months, worse after metformin.",
        clinical_findings="BP 132/84. Weight 79 kg. HbA1c 6.7%.",
        diagnosis="Type 2 diabetes, controlled. Essential hypertension, near target. Metformin intolerance (gastrointestinal).",
        medications="Metformin extended release 500 mg twice daily. Lisinopril 10 mg once daily.",
        treatment_plan="Switch to extended release metformin. Continue lisinopril.",
        advice="Annual dilated eye examination, lipid profile and urine albumin test advised.",
        follow_up="Review in 3 months with HbA1c, lipid profile, urine albumin and eye examination report.")),
)


def at(parts):
    return datetime(*parts, 10, 0, tzinfo=timezone.utc)


Base.metadata.create_all(bind=engine)
db = SessionLocal()
try:
    patient = (
        db.query(Patient).join(Doctor)
        .filter(Doctor.email == DEMO_EMAIL, Patient.patient_code == "CN-DEMO002")
        .first()
    )
    if not patient:
        raise SystemExit("Demo patient not found. Run `python -m app.database.seed_demo` first.")
    if any(report.status == "finalised" for report in patient.reports):
        print(f"{patient.full_name} already has signed reports; nothing changed.")
        raise SystemExit(0)

    # Placeholder visit and one-line records are replaced by the detailed history.
    for visit in patient.consultations:
        if visit.notes == "Synthetic demo visit for interface testing.":
            visit.notes = "Nurse check: BP 134/86. Patient says the evening metformin dose is often missed."
    for item in patient.histories:
        if item.title == "Hypertension":
            item.title, item.details, item.recorded_at = "Essential hypertension", "Diagnosed June 2025", at((2025, 6, 12))
    for medicine in patient.medications:
        if medicine.name == "Lisinopril":
            medicine.instructions = "Once daily"

    for when, fields in REPORTS:
        visit = Consultation(patient_id=patient.id, doctor_id=patient.doctor_id, consulted_at=at(when), status="completed", notes="")
        db.add(visit); db.flush()
        db.add(ClinicalReport(patient_id=patient.id, doctor_id=patient.doctor_id, consultation_id=visit.id, status="finalised",
                              created_at=at(when), updated_at=at(when), finalised_at=at(when), **fields))

    db.add(MedicalHistory(patient_id=patient.id, category="condition", title="Type 2 diabetes mellitus", details="Diagnosed February 2026", recorded_at=at((2026, 2, 5))))
    db.add(Allergy(patient_id=patient.id, substance="Amoxicillin", reaction="Urticarial rash", severity="moderate"))
    db.add(Medication(patient_id=patient.id, name="Metformin extended release", dose="500 mg", instructions="Twice daily"))
    db.commit()
    print(f"Added {len(REPORTS)} signed reports to {patient.full_name} ({patient.patient_code}).")
finally:
    db.close()
