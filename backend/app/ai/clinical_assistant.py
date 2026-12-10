from app.ai.llm_service import LocalLLMService


class ClinicalAssistant:
    def __init__(self, llm: LocalLLMService):
        self.llm = llm

    def answer(self, patient_context: str, question: str) -> str:
        prompt = (
            "You are a clinical record assistant for a licensed clinician. Answer only "
            "from the patient record below. Do not diagnose, recommend treatment, or "
            "invent missing facts. If the record does not contain the answer, say so. "
            "Keep the answer concise and identify uncertainty.\n\n"
            f"PATIENT RECORD:\n{patient_context[:20000]}\n\n"
            f"CLINICIAN QUESTION:\n{question[:1000]}\n\n"
            "Answer using only documented facts."
        )
        return self.llm.generate(prompt)
