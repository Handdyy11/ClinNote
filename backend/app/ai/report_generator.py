from pydantic import BaseModel, ValidationError

from app.ai.llm_service import LocalLLMService

class StructuredReport(BaseModel):
    chief_complaint: str = ""; history_present_illness: str = ""; medical_history: str = ""
    clinical_findings: str = ""; diagnosis: str = ""; medications: str = ""
    treatment_plan: str = ""; advice: str = ""; follow_up: str = ""

class ReportGenerator:
    def __init__(self, llm: LocalLLMService):
        self.llm = llm

    def generate(self, transcript: str, patient_context: str = "") -> StructuredReport:
        prompt = (
            "Create a structured draft clinical report from the visit transcript and "
            "documented patient history below. Use only facts explicitly provided. "
            "Do not infer a diagnosis, medication, or treatment plan; leave a field "
            "empty when the source does not support it. Return only a JSON object with "
            "these string keys: chief_complaint, history_present_illness, medical_history, "
            "clinical_findings, diagnosis, medications, treatment_plan, advice, follow_up. "
            "This is an unverified draft for clinician review.\n\n"
            f"DOCUMENTED PATIENT HISTORY:\n{patient_context[:12000]}\n\n"
            f"VISIT TRANSCRIPT:\n{transcript[:50000]}"
        )
        response = self.llm.generate(prompt, json_mode=True)
        try:
            return StructuredReport.model_validate_json(response)
        except ValidationError as exc:
            raise ValueError("The local model did not return a valid structured report.") from exc
