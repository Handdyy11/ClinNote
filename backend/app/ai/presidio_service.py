"""Mask personal identifiers before any patient text is given to the language model.

Three layers, all on this computer:
1. identifiers already on file (the patient's, their contact's and the doctor's details),
2. fixed rules for phone numbers, email, Aadhaar, PAN, ABHA, record numbers and addresses,
3. Microsoft Presidio with a local spaCy model for other people's names and places.

Placeholders are swapped back into the model's answer, and the mapping only lives for
that one request. If masking cannot run, nothing is sent to the model.
"""
import re
from collections.abc import Iterable, Iterator
from datetime import date
from functools import lru_cache

SPACY_MODEL = "en_core_web_md"
# Bump when masking changes so cached summaries are rebuilt.
REDACTION_VERSION = "1"


class RedactionUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _analyzer():
    try:
        import spacy
        from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
        from presidio_analyzer.nlp_engine import NlpEngineProvider
        from presidio_analyzer.predefined_recognizers import SpacyRecognizer

        # Never download anything while handling patient text.
        if not spacy.util.is_package(SPACY_MODEL):
            raise OSError(f"{SPACY_MODEL} is not installed")
        engine = NlpEngineProvider(nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": SPACY_MODEL}],
        }).create_engine()
        # Only the name and place recogniser: some of Presidio's others look things up online.
        registry = RecognizerRegistry(supported_languages=["en"])
        registry.add_recognizer(SpacyRecognizer(supported_language="en", supported_entities=["PERSON", "LOCATION"]))
        return AnalyzerEngine(nlp_engine=engine, registry=registry, supported_languages=["en"])
    except Exception as exc:
        raise RedactionUnavailable(
            "Personal details could not be masked, so nothing was sent to the AI. "
            "Install the packages in requirements.txt."
        ) from exc


# Clinical words the name finder sometimes mistakes for a person or place.
CLINICAL_WORDS = frozenset("""
metformin lisinopril amoxicillin azithromycin paracetamol ibuprofen cetirizine atorvastatin amlodipine telmisartan
glimepiride insulin levothyroxine pantoprazole omeprazole aspirin clopidogrel losartan penicillin vitamin sulfa latex
hba1c hdl ldl tsh wbc rbc ecg bp spo2 haemoglobin hemoglobin platelet creatinine glucose cholesterol thyroid urine blood
serum plasma fasting liver kidney gall bladder ultrasound echogenicity fatty impression patient doctor dr nurse
diabetes mellitus hypertension asthma migraine anaemia anemia neuropathy pharyngitis otitis urticarial rash fever cough
headache allergy allergic report lab diagnostics radiologist pathologist abdomen chest knee ear throat tonsils
gargles saltwater tablet capsule syrup dose mg mcg ml januray january february march april may june july august
september october november december monday tuesday wednesday thursday friday saturday sunday morning evening night
today yesterday follow review advice plan findings complaint history medication medicine allergen summary visit
aadhaar pan abha uhid mrn address phone email name code clinic hospital laboratory family sister brother
""".split())

PHONE = r"(?<![\w,.])(?:\+?91[\s-]?)?(?:\d[\s-]?){4}\d(?:[\s-]?\d){5}(?![\w,.]\d)(?!\w)"
RULES: tuple[tuple[str, str, int], ...] = (
    # (kind, pattern, group holding the identifier)
    ("EMAIL", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", 0),
    ("LINK", r"\b(?:https?://|www\.)\S+", 0),
    ("ID", r"(?<![\d,])\d{2}-\d{4}-\d{4}-\d{4}(?![\d,])", 0),  # ABHA
    ("ID", r"(?<![\d,])\d{4}[\s-]\d{4}[\s-]\d{4}(?![\d,])", 0),  # Aadhaar
    ("ID", r"(?<![\d,])\d{12}(?![\d,])", 0),
    ("ID", r"\b[A-Z]{5}\d{4}[A-Z]\b", 0),  # PAN
    ("ID", r"(?i:\b(?:MRN|UHID|ABHA|Aadhaar|PAN|patient\s*id|reg(?:istration)?\.?\s*no\.?|lab\s*no\.?|sample\s*id|policy\s*no\.?))\s*[:#-]?\s*([A-Za-z0-9/-]*\d[A-Za-z0-9/-]*)", 1),
    ("PHONE", PHONE, 0),
    ("PHONE", r"\+\d{1,3}(?:[\s-]?\d){7,12}(?!\w)", 0),
    ("ADDRESS", r"(?im)\b(?:address|residence)\s*[:\-]\s*([^\n]+)", 1),
    ("ADDRESS", r"\b[A-Z][a-z]+\s*[-,]?\s*[1-9]\d{2}\s?\d{3}(?![\d,])", 0),  # city and PIN code
    ("DOB", r"(?i:\b(?:DOB|date of birth|born on)\b)\s*[:\-]?\s*(\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|\d{1,2}\s+[A-Za-z]+\s+\d{4})", 1),
    ("PERSON", r"(?i:\b(?:patient(?:\s+name)?|name of patient|referred by|consultant|name)\s*:)\s*((?:(?:Mr|Mrs|Ms|Dr)\.?\s+)?[A-Z][A-Za-z.]*(?:[ \t][A-Z][A-Za-z.]*){0,3})(?=[ \t]{2,}|\n|$|[,;(]|[ \t]+(?:Age|Sex|Gender|Sample|Date))", 1),
    ("PERSON", r"\b(?:Dr|Mr|Mrs|Ms|Smt|Shri)\.?[ \t]+((?:[A-Z]\.[ \t]?)*[A-Z][a-z]+(?:[ \t][A-Z][a-z]+){0,2})", 1),
)


def _known_pattern(value: str, kind: str) -> str:
    if kind == "PHONE":
        # The same number however it is spaced.
        digits = re.sub(r"\D", "", value)[-10:]
        return r"(?:\+?91[\s-]?)?" + r"[\s-]?".join(digits)
    return rf"(?<![A-Za-z0-9]){re.escape(value)}(?![A-Za-z0-9])"


class Redactor:
    """Masks one request's text, using the same placeholder for the same detail throughout."""

    def __init__(self, patient=None, doctor=None, clinical_terms: Iterable[str] = ()):
        self._originals: dict[str, str] = {}  # placeholder -> original wording
        self._placeholders: dict[tuple[str, str], str] = {}
        self._full_names: dict[str, str] = {}  # used when a placeholder is restored
        self._allowed = set(CLINICAL_WORDS)
        for term in clinical_terms:
            self._allowed.update(re.findall(r"[a-z0-9]+", term.lower()))
        self._known: list[tuple[str, str, str | None]] = []  # value, kind, fixed placeholder
        if patient is not None:
            self._add_patient(patient)
        if doctor is not None:
            self._add_person(doctor.name, "[DOCTOR]")
            self._add(doctor.registration_number, "ID")
            self._add(doctor.clinic_name, "CLINIC")
            self._add(doctor.email, "EMAIL")
            self._add(doctor.phone, "PHONE")
        # Longest first, so a full name is replaced before its parts.
        self._known.sort(key=lambda item: len(item[0]), reverse=True)

    def _add(self, value, kind, placeholder=None):
        value = (value or "").strip()
        if len(value) >= 3 and (kind != "PHONE" or len(re.sub(r"\D", "", value)) >= 10):
            self._known.append((value, kind, placeholder))

    def _add_person(self, name, placeholder):
        name = re.sub(r"^(?:Dr|Mr|Mrs|Ms)\.?\s+", "", (name or "").strip(), flags=re.IGNORECASE)
        self._full_names[placeholder] = name
        self._add(name, "PERSON", placeholder)
        for part in name.split():
            if part.lower() not in self._allowed:
                self._add(part, "PERSON", placeholder)

    def _add_patient(self, patient):
        self._add_person(patient.full_name, "[PATIENT]")
        self._add(patient.patient_code, "ID")
        self._add(patient.phone, "PHONE")
        self._add(patient.email, "EMAIL")
        if isinstance(patient.date_of_birth, date):
            born = patient.date_of_birth
            for written in (f"{born:%Y-%m-%d}", f"{born:%d-%m-%Y}", f"{born:%d/%m/%Y}", f"{born:%d %B %Y}", f"{born:%d %b %Y}"):
                self._add(written, "DOB")
        contact = patient.emergency_contact or ""
        for phone in re.findall(r"\+?\d[\d\s-]{8,}\d", contact):
            self._add(phone, "PHONE")
        name = re.split(r"[·,;|\d+(\-]", contact)[0].strip()
        if name:
            self._add_person(name, "[CONTACT]")

    def _placeholder(self, kind: str, original: str, fixed: str | None = None) -> str:
        if fixed:
            self._originals.setdefault(fixed, self._full_names.get(fixed, original))
            return fixed
        key = (kind, original.lower())
        if key not in self._placeholders:
            number = sum(1 for existing, _ in self._placeholders if existing == kind) + 1
            self._placeholders[key] = f"[{kind}_{number}]"
            self._originals[self._placeholders[key]] = original
        return self._placeholders[key]

    def _is_clinical(self, text: str) -> bool:
        words = re.findall(r"[a-z0-9]+", text.lower())
        return not words or any(word in self._allowed or any(c.isdigit() for c in word) for word in words)

    def mask(self, text: str) -> str:
        if not text:
            return text
        analyzer = _analyzer()  # fails here, before anything is sent, if masking cannot run

        def apply_known(text):
            for value, kind, fixed in self._known:
                text = re.sub(_known_pattern(value, kind),
                              lambda found, kind=kind, fixed=fixed: self._placeholder(kind, found.group(), fixed),
                              text, flags=re.IGNORECASE)
            return text

        # Whole email addresses and links go first, or a name inside one would be masked on its own.
        for number, (kind, pattern, group) in enumerate(RULES):
            if number == 2:
                text = apply_known(text)
            def replace(found, kind=kind, group=group):
                original = found.group(group)
                if "[" in original or (kind == "PERSON" and self._is_clinical(original)):
                    return found.group()
                start, end = found.start(group) - found.start(), found.end(group) - found.start()
                return found.group()[:start] + self._placeholder(kind, original) + found.group()[end:]
            text = re.sub(pattern, replace, text)

        # Names and places not on file. Read line by line so a name never runs into the next line.
        lines = text.split("\n")
        for index, line in enumerate(lines):
            if not re.search(r"[A-Za-z]{2}", line):
                continue
            found = analyzer.analyze(line, language="en", entities=["PERSON", "LOCATION"], score_threshold=0.6)
            for result in sorted(found, key=lambda r: r.start, reverse=True):
                original = line[result.start:result.end]
                if "[" in original or "]" in original or not original[:1].isupper() or self._is_clinical(original):
                    continue
                kind = "PERSON" if result.entity_type == "PERSON" else "PLACE"
                line = line[: result.start] + self._placeholder(kind, original) + line[result.end:]
            lines[index] = line
        return "\n".join(lines)

    def restore(self, text: str) -> str:
        for placeholder, original in sorted(self._originals.items(), key=lambda item: len(item[0]), reverse=True):
            text = re.sub(re.escape(placeholder), lambda _: original, text, flags=re.IGNORECASE)
        return text

    def restore_stream(self, pieces: Iterator[str]) -> Iterator[str]:
        """Restore a streamed answer, holding back a placeholder that is only half written."""
        held = ""
        for piece in pieces:
            held += piece
            start = held.rfind("[")
            cut = start if start >= 0 and "]" not in held[start:] and len(held) - start < 24 else len(held)
            if cut:
                yield self.restore(held[:cut])
                held = held[cut:]
        if held:
            yield self.restore(held)

    @property
    def count(self) -> int:
        """How many different personal details were masked."""
        return len(self._originals)
