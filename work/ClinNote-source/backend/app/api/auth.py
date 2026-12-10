from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.entities import Doctor
from app.schemas.dto import AuthLogin, AuthRegister, TokenOut, DoctorOut, DoctorProfileUpdate
from app.core.security import hash_password, verify_password, make_token
from app.core.deps import current_doctor

router = APIRouter(prefix="/auth", tags=["Authentication"])

def response(doctor): return {"access_token": make_token(str(doctor.id)), "token_type": "bearer", "doctor": DoctorOut.model_validate(doctor)}

@router.post("/register", response_model=TokenOut, status_code=201)
def register(data: AuthRegister, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.query(Doctor).filter(Doctor.email == email).first(): raise HTTPException(409, "An account with this email already exists")
    doctor = Doctor(name=data.name.strip(), email=email, password_hash=hash_password(data.password), role="doctor")
    db.add(doctor); db.commit(); db.refresh(doctor)
    return response(doctor)

@router.post("/login", response_model=TokenOut)
def login(data: AuthLogin, db: Session = Depends(get_db)):
    doctor = db.query(Doctor).filter(Doctor.email == data.email.lower()).first()
    if not doctor or not verify_password(data.password, doctor.password_hash): raise HTTPException(401, "Email or password is incorrect")
    return response(doctor)

@router.get("/me", response_model=DoctorOut)
def me(doctor: Doctor = Depends(current_doctor)): return doctor

@router.patch("/me", response_model=DoctorOut)
def update_profile(data: DoctorProfileUpdate, doctor: Doctor = Depends(current_doctor), db: Session = Depends(get_db)):
    for key, value in data.model_dump().items(): setattr(doctor, key, value)
    db.commit(); db.refresh(doctor); return doctor
