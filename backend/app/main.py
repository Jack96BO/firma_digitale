from fastapi import FastAPI

from app.core.config import settings
from app.core.database import Base, engine
from app.routers.audit import router as audit_router
from app.routers.auth import router as auth_router
from app.routers.legal import router as legal_router
from app.routers.signature import router as signature_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.app_name, version="1.0.0")

app.include_router(auth_router)
app.include_router(signature_router)
app.include_router(legal_router)
app.include_router(audit_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "env": settings.app_env}
