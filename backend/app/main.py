
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging

from app.config import settings
from app.database import Base, engine
from app.migrations import migrate
from app.routers import auth, requests, staff


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create missing tables, then apply the starter-to-workflow schema upgrade.
    if not settings.demo_mode and (len(settings.secret_key) < 32 or "development" in settings.secret_key):
        raise RuntimeError("Production requires a strong non-demo SECRET_KEY")
    if settings.run_schema_init:
        Base.metadata.create_all(bind=engine)
        migrate()
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="CTMS API",
    description="Credit Transfer Management System — Team T019",
    version="0.1.0",
    lifespan=lifespan,
)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    logging.getLogger("ctms").error("Unexpected server failure", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail":"Unexpected server error. Please try again."})

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth.router, prefix="/api")
app.include_router(requests.router, prefix="/api")
app.include_router(staff.router, prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok", "service": "ctms-api"}

@app.get("/ready")
def ready():
    from sqlalchemy import text
    from fastapi import HTTPException
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(503, "Database unavailable")
    return {"status": "ready"}
