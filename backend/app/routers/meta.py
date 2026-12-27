from fastapi import APIRouter, Depends
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app import hunar_client
from app.config import settings
from app.db import get_db
from app.models import AttendanceEvent, Candidate, Job, OutreachCampaign, OutreachMessage, Site, VoiceAgent, VoiceCall, Worker
from app.security import require_api_auth

router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "ok": db_ok,
        "product": "Hirynex",
        "version": "2.0.0",
        "db_ok": db_ok,
    }


@router.get("/status", dependencies=[Depends(require_api_auth)])
async def status(db: Session = Depends(get_db)):
    numbers = None
    hunar_ok = False
    hunar_error = None
    if settings.hunar_api_key:
        try:
            numbers = await hunar_client.list_numbers()
            hunar_ok = True
        except Exception as exc:
            hunar_error = str(getattr(exc, "detail", exc))
    return {
        "hunar_configured": bool(settings.hunar_api_key),
        "hunar_ok": hunar_ok,
        "hunar_error": hunar_error,
        "pdl_configured": bool(settings.pdl_api_key),
        "apollo_configured": bool(settings.apollo_api_key),
        "twilio_configured": bool(
            settings.twilio_account_sid and settings.twilio_auth_token and settings.twilio_whatsapp_from
        ),
        "smtp_configured": bool(settings.smtp_host),
        "auth_enabled": bool(settings.api_auth_token),
        "webhook_signing_enabled": bool(settings.hunar_webhook_secret),
        "public_base_url": settings.public_base_url,
        "counts": {
            "jobs": db.query(func.count(Job.id)).scalar() or 0,
            "candidates": db.query(func.count(Candidate.id)).scalar() or 0,
            "agents": db.query(func.count(VoiceAgent.id)).scalar() or 0,
            "calls": db.query(func.count(VoiceCall.id)).scalar() or 0,
            "campaigns": db.query(func.count(OutreachCampaign.id)).scalar() or 0,
            "messages": db.query(func.count(OutreachMessage.id)).scalar() or 0,
            "sites": db.query(func.count(Site.id)).scalar() or 0,
            "workers": db.query(func.count(Worker.id)).scalar() or 0,
            "attendance_events": db.query(func.count(AttendanceEvent.id)).scalar() or 0,
        },
        "numbers": numbers,
    }
