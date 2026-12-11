"""Shared wording for uploaded reports, used by the API, summary, chat and report draft."""
from app.ai.document_reader import abnormal_results, impression
from app.models.entities import Patient, PatientDocument


def findings(document: PatientDocument) -> dict:
    text = document.text or ""
    return {"abnormal": abnormal_results(text), "impression": impression(text)}


def findings_line(document: PatientDocument) -> str:
    found = findings(document)
    parts = []
    if found["abnormal"]:
        parts.append("outside reference range: " + "; ".join(found["abnormal"]))
    if found["impression"]:
        parts.append("impression: " + found["impression"])
    return " | ".join(parts)


def new_since_last_signed_report(patient: Patient) -> list[PatientDocument]:
    """Reports the doctor has not yet had a signed visit report for."""
    # SQLite returns stored times without a timezone; all of them are UTC.
    signed = [r.finalised_at.replace(tzinfo=None) for r in patient.reports if r.finalised_at]
    last = max(signed, default=None)
    new = [d for d in patient.documents if last is None or d.uploaded_at.replace(tzinfo=None) > last]
    return sorted(new, key=lambda d: d.report_date)


def draft_findings(patient: Patient) -> tuple[str, list[str]]:
    """Lines to add to a report's clinical findings, and which files they came from."""
    lines, sources = [], []
    for document in new_since_last_signed_report(patient):
        line = findings_line(document)
        if line:
            lines.append(f"From uploaded {document.category.lower()} dated {document.report_date:%d %b %Y}: {line}")
            sources.append(document.title)
    return "\n".join(lines), sources
