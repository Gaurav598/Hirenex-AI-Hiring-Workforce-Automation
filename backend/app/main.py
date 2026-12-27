from contextlib import asynccontextmanager
import logging
import os
import uuid

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.db import Base, engine, ensure_schema_columns
from app.models import *  # noqa: F401,F403
from app.routers import agents, attendance, calls, candidates, dashboard, jobs, meta, outreach, search, webhooks
from app.security import require_api_auth

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("hirynex.app")


def _ensure_seed() -> None:
    """Create tables, run additive column migrations, and seed once."""
    Base.metadata.create_all(bind=engine)
    ensure_schema_columns()
    try:
        from seed import seed

        seed()
    except Exception as exc:  # pragma: no cover
        logger.warning("Seed skipped: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _ensure_seed()
    yield


app = FastAPI(title="Hirynex", version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_and_request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("Unhandled error request_id=%s path=%s", request_id, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error", "request_id": request_id})
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


# Health and webhooks manage their own public/HMAC policies.
app.include_router(meta.router)
app.include_router(webhooks.router)

# Protected routers enforce optional API_AUTH_TOKEN when configured.
_auth_deps = [Depends(require_api_auth)]
app.include_router(jobs.router, dependencies=_auth_deps)
app.include_router(candidates.router, dependencies=_auth_deps)
app.include_router(agents.router, dependencies=_auth_deps)
app.include_router(calls.router, dependencies=_auth_deps)
app.include_router(search.router, dependencies=_auth_deps)
app.include_router(outreach.router, dependencies=_auth_deps)
app.include_router(attendance.router, dependencies=_auth_deps)
app.include_router(dashboard.router, dependencies=_auth_deps)


@app.get("/")
def root():
    return {
        "ok": True,
        "product": "Hirynex API",
        "version": "2.0.0",
        "docs": "/docs",
        "health": "/api/health",
        "auth_enabled": bool(settings.api_auth_token),
        "webhook_signing_enabled": bool(settings.hunar_webhook_secret),
        "vercel": bool(os.getenv("VERCEL")),
    }
