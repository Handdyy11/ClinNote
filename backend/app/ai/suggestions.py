"""Questions worth asking about this patient, worked out from the record without the model."""
import re
from datetime import date

from app.ai.clinical_assistant import READINGS
from app.models.entities import Patient
from app.services.documents import findings

MAX_SUGGESTIONS = 5


def suggest_questions(patient: Patient, today: date) -> list[str]:
    superseded = {r.amended_from_id for r in patient.reports if r.status == "finalised" and r.amended_from_id}
    signed = sorted(
        (r for r in patient.reports if r.status == "finalised" and r.id not in superseded),
        key=lambda r: r.consultation.consulted_at if r.consultation else r.created_at,
    )
    documents = sorted(patient.documents, key=lambda d: d.report_date, reverse=True)
    questions = []

    found = [(d, findings(d)) for d in documents]
    if abnormal := next((d for d, f in found if f["abnormal"]), None):
        questions.append(f"What was abnormal in the {abnormal.category.lower()} of {abnormal.report_date:%d %b %Y}?")
    if patient.allergies:
        questions.append(f"What is recorded about the {patient.allergies[0].substance} allergy?")

    texts = [r.clinical_findings or "" for r in signed] + [d.text or "" for d in documents]
    for label, pattern, _unit in READINGS:
        # A trend needs at least two readings.
        if sum(bool(re.search(pattern, text, re.IGNORECASE)) for text in texts) > 1:
            name = label if label == "HbA1c" else label.lower()
            questions.append(f"How has {name} changed over time?")
            break

    if signed and (signed[-1].follow_up or signed[-1].treatment_plan).strip():
        questions.append("What was advised at the last visit and is still pending?")
    if current := next((m for m in patient.medications if m.active), None):
        questions.append(f"When was {current.name} started or changed?")
    if shown := next((d for d, f in found if f["impression"]), None):
        questions.append(f"What did the {shown.category.lower()} of {shown.report_date:%d %b %Y} show?")
    if any(a.status == "scheduled" and a.starts_at.date() >= today for a in patient.appointments):
        questions.append("When is the next appointment and what is it for?")

    if not (patient.reports or documents or patient.consultations):
        return ["Are there any recorded allergies?", "What medications are on file?"]
    return ["Summarise patient history", *questions][:MAX_SUGGESTIONS]
