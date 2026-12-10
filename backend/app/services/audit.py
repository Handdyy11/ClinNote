from sqlalchemy.orm import Session
from app.models.entities import AuditLog

def record(db: Session, doctor_id: int, action: str, resource_type: str, resource_id: int | str):
    db.add(AuditLog(doctor_id=doctor_id, action=action, resource_type=resource_type, resource_id=str(resource_id)))
