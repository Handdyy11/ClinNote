class ClinicalAssistant:
    def answer(self, patient_context: str, question: str) -> str:
        raise RuntimeError("The local clinical assistant is not configured. No patient context was processed.")
