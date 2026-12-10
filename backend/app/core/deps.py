from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.core.security import token_subject
from app.models.entities import Doctor

oauth = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

def current_doctor(token: str = Depends(oauth), db: Session = Depends(get_db)) -> Doctor:
    subject = token_subject(token)
    doctor = db.query(Doctor).filter(Doctor.id == int(subject)).first() if subject and subject.isdigit() else None
    if not doctor:
        raise HTTPException(status_code=401, detail="Invalid or expired authentication token", headers={"WWW-Authenticate": "Bearer"})
    if doctor.role != "doctor":
        raise HTTPException(status_code=403, detail="This role cannot access the doctor workspace")
    return doctor
