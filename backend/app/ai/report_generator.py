from pydantic import BaseModel

class StructuredReport(BaseModel):
    chief_complaint: str = ""; history_present_illness: str = ""; medical_history: str = ""
    clinical_findings: str = ""; diagnosis: str = ""; medications: str = ""
    treatment_plan: str = ""; advice: str = ""; follow_up: str = ""

class ReportGenerator:
    def __init__(self, llm): self.llm = llm
    def generate(self, transcript: str) -> StructuredReport:
        raise RuntimeError("Report generation is unavailable until local Whisper, PII detection, and Ollama are configured.")
