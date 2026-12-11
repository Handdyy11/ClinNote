from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database.session import Base, engine
from app.models import entities  # register mapped models
from app.api import auth, patients, consultations, reports, dashboard, clinical_ai, documents

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(title="ClinNote API", description="Privacy-first clinical documentation API. Patient data is synthetic for this development build.", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
for router in (auth.router, patients.router, consultations.router, reports.router, dashboard.router, clinical_ai.router, documents.router): app.include_router(router, prefix="/api")

@app.get("/health", tags=["System"])
def health(): return {"status": "ok", "ai_services": "optional_local"}
