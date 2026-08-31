from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.agent import router as agent_router
from app.core.config import get_settings
from app.core.errors import PaytrixError
from app.db.database import Base, SessionLocal, engine
from app.db.seed import seed_demo_data

settings = get_settings()
app = FastAPI(title="Paytrix", version=settings.version, description="Safety-first agentic commerce infrastructure")
app.include_router(agent_router)


@app.on_event("startup")
def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_demo_data(db)


@app.exception_handler(PaytrixError)
async def paytrix_error_handler(_: Request, error: PaytrixError) -> JSONResponse:
    return JSONResponse(error.status_code, {"error": {"code": error.code, "message": error.message, "retryable": error.retryable}})


@app.get("/api/v1/health", tags=["system"])
def health() -> dict:
    return {"status": "ok", "payment_mode": settings.payment_mode, "database": "ok", "version": settings.version}
