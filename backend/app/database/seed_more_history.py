"""Synthetic multi-visit history for two more demo patients, Kiran Joshi and Rahul Chavan.

Run after seed_demo, from the backend folder: `python -m app.database.seed_more_history`.
Safe to run twice: a patient who already has signed reports is left alone.
"""
from datetime import datetime, timezone

from app.database.session import Base, engine, SessionLocal
from app.models.entities import Doctor, Patient, MedicalHistory, Consultation, ClinicalReport, Medication

# Same account as seed_demo; importing that module would re-run the whole seed.
DEMO_EMAIL = "demo@clinnote.example.com"

HISTORY = {
    "CN-DEMO001": dict(  # Kiran Joshi: allergic rhinitis that became mild asthma
        reports=(
            ((2025, 3, 18), dict(
                chief_complaint="Sneezing and blocked nose for three weeks",
                history_present_illness="Sneezing, watery eyes and a blocked nose, worse in the morning and around dust. No fever.",
                clinical_findings="Pale nasal lining with clear discharge. Chest clear. BP 118/76. Weight 64 kg.",
                diagnosis="Seasonal allergic rhinitis",
                medications="Cetirizine 10 mg once daily at night",
                treatment_plan="Start cetirizine. Avoid dust. Saline nasal rinse.",
                advice="Avoid penicillin-group antibiotics (recorded allergy).",
                follow_up="Review in 6 weeks if symptoms persist.")),
            ((2025, 10, 7), dict(
                chief_complaint="Night cough and wheeze for two weeks",
                history_present_illness="Cough and wheeze at night after a viral cold, worse in cold air. Taking cetirizine daily.",
                clinical_findings="Mild wheeze on breathing out. SpO2 98%. Peak flow 410 L/min. BP 120/78. Weight 65 kg.",
                diagnosis="Mild intermittent asthma. Seasonal allergic rhinitis.",
                medications="Salbutamol inhaler 100 mcg when needed. Cetirizine 10 mg once daily.",
                treatment_plan="Salbutamol when needed. Inhaler technique taught. Avoid triggers.",
                follow_up="Review in 3 months with a peak flow record.")),
            ((2026, 3, 24), dict(
                chief_complaint="Asthma review",
                history_present_illness="Wheeze twice a week and night cough once a week. Uses salbutamol about three times a week.",
                clinical_findings="Chest clear. Peak flow 430 L/min. BP 118/76. Weight 66 kg.",
                diagnosis="Mild persistent asthma, partly controlled. Seasonal allergic rhinitis.",
                medications="Budesonide inhaler 200 mcg twice daily. Salbutamol 100 mcg when needed. Cetirizine 10 mg once daily.",
                treatment_plan="Start budesonide inhaler. Rinse mouth after each use.",
                advice="Avoid dust and smoke. Keep a symptom diary.",
                follow_up="Review in 3 months.")),
            ((2026, 9, 15), dict(
                chief_complaint="Asthma review",
                history_present_illness="Night cough has stopped. Uses salbutamol about once a week.",
                clinical_findings="Chest clear. Peak flow 465 L/min. BP 116/74. Weight 65 kg.",
                diagnosis="Mild asthma, well controlled. Seasonal allergic rhinitis.",
                medications="Budesonide inhaler 200 mcg twice daily. Salbutamol 100 mcg when needed. Cetirizine 10 mg once daily.",
                treatment_plan="Continue budesonide. Check eosinophil count and IgE.",
                follow_up="Review in 3 months with blood test results.")),
        ),
        history=(("Mild asthma", "Diagnosed October 2025", (2025, 10, 7)),),
        medications=(("Budesonide inhaler", "200 mcg", "Twice daily"), ("Salbutamol inhaler", "100 mcg", "When needed"), ("Cetirizine", "10 mg", "Once daily")),
    ),
    "CN-DEMO003": dict(  # Rahul Chavan: iron deficiency anaemia and migraine
        reports=(
            ((2025, 5, 9), dict(
                chief_complaint="Tiredness and headaches for a month",
                history_present_illness="Tired through the day, with evening headaches after long screen hours. Vegetarian diet. No bleeding.",
                clinical_findings="Pale inner eyelids. BP 112/70. Pulse 88. Weight 61 kg. Haemoglobin 8.9 g/dL.",
                diagnosis="Iron deficiency anaemia",
                medications="Ferrous ascorbate 100 mg once daily",
                treatment_plan="Start iron tablets. Iron-rich food with a source of vitamin C.",
                follow_up="Repeat haemoglobin in 8 weeks.")),
            ((2025, 7, 14), dict(
                chief_complaint="Anaemia review",
                history_present_illness="Less tired. Mild constipation with the iron tablets.",
                clinical_findings="BP 114/72. Weight 62 kg. Haemoglobin 10.2 g/dL.",
                diagnosis="Iron deficiency anaemia, improving",
                medications="Ferrous ascorbate 100 mg once daily",
                treatment_plan="Continue iron for three more months. More fibre and water.",
                follow_up="Repeat blood count in 3 months.")),
            ((2025, 10, 21), dict(
                chief_complaint="Recurring one-sided headaches",
                history_present_illness="Throbbing right-sided headache about twice a month with light sensitivity, lasting a few hours. Eases with rest.",
                clinical_findings="Nervous system examination normal. BP 116/74. Weight 63 kg. Haemoglobin 12.4 g/dL.",
                diagnosis="Migraine without aura. Iron deficiency anaemia, resolving.",
                medications="Paracetamol 500 mg when needed for headache. Ferrous ascorbate 100 mg once daily.",
                treatment_plan="Headache diary. Regular sleep and meals. Limit screen time.",
                advice="Do not skip meals. Drink water through the day.",
                follow_up="Review in 3 months. Stop iron if haemoglobin is normal.")),
            ((2026, 8, 4), dict(
                chief_complaint="Headache review and tiredness",
                history_present_illness="Headaches down to about once a month. Still tired. Works long hours indoors.",
                clinical_findings="BP 114/72. Weight 63 kg. Haemoglobin 13.9 g/dL.",
                diagnosis="Migraine, improved. Iron deficiency anaemia, resolved. Low vitamin D suspected.",
                medications="Paracetamol 500 mg when needed for headache.",
                treatment_plan="Stop iron. Check vitamin D and iron stores.",
                advice="Sun exposure for 20 minutes daily.",
                follow_up="Review in 3 months with vitamin D, ferritin and haemoglobin results.")),
        ),
        history=(("Iron deficiency anaemia", "Diagnosed May 2025", (2025, 5, 9)), ("Migraine", "Diagnosed October 2025", (2025, 10, 21))),
        medications=(("Paracetamol", "500 mg", "When needed for headache"),),
    ),
}


def at(parts):
    return datetime(*parts, 10, 0, tzinfo=timezone.utc)


Base.metadata.create_all(bind=engine)
db = SessionLocal()
try:
    for code, plan in HISTORY.items():
        patient = (
            db.query(Patient).join(Doctor)
            .filter(Doctor.email == DEMO_EMAIL, Patient.patient_code == code)
            .first()
        )
        if not patient:
            print(f"{code} not found. Run `python -m app.database.seed_demo` first.")
            continue
        if any(report.status == "finalised" for report in patient.reports):
            print(f"{patient.full_name} already has signed reports; nothing changed.")
            continue
        # The one-line placeholder condition is replaced by the real history below.
        for item in list(patient.histories):
            if item.details == "Synthetic demo record for interface testing.":
                db.delete(item)
        for when, fields in plan["reports"]:
            visit = Consultation(patient_id=patient.id, doctor_id=patient.doctor_id, consulted_at=at(when), status="completed", notes="")
            db.add(visit); db.flush()
            db.add(ClinicalReport(patient_id=patient.id, doctor_id=patient.doctor_id, consultation_id=visit.id, status="finalised",
                                  created_at=at(when), updated_at=at(when), finalised_at=at(when), **fields))
        for title, details, when in plan["history"]:
            db.add(MedicalHistory(patient_id=patient.id, category="condition", title=title, details=details, recorded_at=at(when)))
        for name, dose, instructions in plan["medications"]:
            db.add(Medication(patient_id=patient.id, name=name, dose=dose, instructions=instructions))
        print(f"Added {len(plan['reports'])} signed reports to {patient.full_name} ({patient.patient_code}).")
    db.commit()
finally:
    db.close()
