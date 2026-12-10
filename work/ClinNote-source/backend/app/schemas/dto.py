from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field

class AuthRegister(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
class AuthLogin(BaseModel):
    email: EmailStr
    password: str
class DoctorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; name: str; email: str; role: str; registration_number: str | None = None; clinic_name: str | None = None; phone: str | None = None
class DoctorProfileUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    registration_number: str | None = Field(default=None, max_length=100)
    clinic_name: str | None = Field(default=None, max_length=160)
    phone: str | None = Field(default=None, max_length=50)
class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    doctor: DoctorOut
class PatientIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    date_of_birth: date
    gender: str = "Not specified"
    phone: str | None = None
    email: EmailStr | None = None
    blood_group: str | None = None
    emergency_contact: str | None = None
class PatientOut(PatientIn):
    model_config = ConfigDict(from_attributes=True)
    id: int; patient_code: str; created_at: datetime
class AllergyIn(BaseModel):
    substance: str; reaction: str | None = None; severity: str = "unknown"
class HistoryIn(BaseModel):
    category: str = "condition"; title: str; details: str | None = None
class ConsultationIn(BaseModel):
    patient_id: int; consulted_at: datetime | None = None; notes: str = ""; status: str = "pending"
class TranscriptIn(BaseModel):
    text: str
class ConsultationUpdate(BaseModel):
    notes: str | None = None
    status: str | None = None
class MedicationIn(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    dose: str | None = None
    instructions: str | None = None
    active: bool = True
class AppointmentIn(BaseModel):
    patient_id: int
    starts_at: datetime
    reason: str | None = None
    status: str = "scheduled"
class ReportIn(BaseModel):
    patient_id: int
    consultation_id: int | None = None
    chief_complaint: str = ""; history_present_illness: str = ""; medical_history: str = ""
    clinical_findings: str = ""; diagnosis: str = ""; medications: str = ""
    treatment_plan: str = ""; advice: str = ""; follow_up: str = ""
class ReportUpdate(BaseModel):
    chief_complaint: str | None = None; history_present_illness: str | None = None; medical_history: str | None = None
    clinical_findings: str | None = None; diagnosis: str | None = None; medications: str | None = None
    treatment_plan: str | None = None; advice: str | None = None; follow_up: str | None = None
class ReportOut(ReportIn):
    model_config = ConfigDict(from_attributes=True)
    id: int; doctor_id: int; status: str; amended_from_id: int | None = None
    created_at: datetime; updated_at: datetime; finalised_at: datetime | None = None
