import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app import hunar_client
from app.call_sync import TERMINAL_STATUSES, apply_hunar_call_payload
from app.config import settings
from app.db import get_db
from app.models import Candidate, Job, VoiceAgent, VoiceCall, Worker
from app.schemas import CallCreate
from app.security import is_demo_phone, normalize_phone
from app.serializers import call_out

logger = logging.getLogger("hirynex.calls")
router = APIRouter(prefix="/api/calls", tags=["calls"])


@router.get("")
def list_calls(purpose: str | None = None, db: Session = Depends(get_db)):
    q = (
        db.query(VoiceCall)
        .options(joinedload(VoiceCall.candidate), joinedload(VoiceCall.agent))
        .order_by(VoiceCall.id.desc())
    )
    if purpose:
        q = q.filter(VoiceCall.purpose == purpose)
    return [call_out(c) for c in q.all()]


@router.post("/sync-open")
async def sync_open_calls(purpose: str | None = None, db: Session = Depends(get_db)):
    """Pull latest Hunar status for all non-finished calls."""
    q = db.query(VoiceCall).options(joinedload(VoiceCall.candidate), joinedload(VoiceCall.agent))
    if purpose:
        q = q.filter(VoiceCall.purpose == purpose)
    open_calls = [c for c in q.order_by(VoiceCall.id.desc()).all() if str(c.status).upper() not in TERMINAL_STATUSES]
    synced = []
    errors = []
    for call in open_calls[:20]:
        if not call.hunar_call_id:
            continue
        try:
            remote = await hunar_client.get_call(call.hunar_call_id)
            updated = apply_hunar_call_payload(db, remote)
            if updated:
                db.refresh(updated)
                synced.append(call_out(updated))
        except Exception as exc:
            detail = str(getattr(exc, "detail", exc))
            logger.warning("Failed syncing call %s: %s", call.id, detail)
            errors.append({"call_id": call.id, "error": detail})
    return {"synced": len(synced), "failed": len(errors), "errors": errors, "calls": synced}


@router.post("")
async def place_call(payload: CallCreate, db: Session = Depends(get_db)):
    agent = db.query(VoiceAgent).filter(VoiceAgent.id == payload.agent_id).first()
    if not agent or not agent.hunar_agent_id:
        raise HTTPException(400, "Voice agent is missing a Hunar agent id. Create the agent first.")

    job = None
    if payload.job_id is not None:
        job = db.query(Job).filter(Job.id == payload.job_id).first()
        if not job:
            raise HTTPException(404, "Job not found")

    cand = None
    if payload.candidate_id is not None:
        cand = db.query(Candidate).filter(Candidate.id == payload.candidate_id).first()
        if not cand:
            raise HTTPException(404, "Candidate not found")
        if cand.source == "demo":
            raise HTTPException(400, "Demo candidates cannot receive live calls. Add a real, consented candidate first.")
        if cand.status == "opted_out":
            raise HTTPException(400, "Candidate has opted out and cannot be called.")

    if payload.worker_id is not None and not db.query(Worker.id).filter(Worker.id == payload.worker_id).first():
        raise HTTPException(404, "Worker not found")

    number = normalize_phone(payload.mobile_number)
    if is_demo_phone(number):
        raise HTTPException(400, "Cannot place a live call to a blank or demo placeholder phone number.")

    custom = {
        "candidate_name": payload.callee_name.strip(),
        "job_role": job.title if job else payload.purpose,
        "company": job.company if job else "Hiring team",
        "location": job.location if job else "",
        **payload.custom_data,
    }
    remote_body = {
        "agent_id": agent.hunar_agent_id,
        "callee_name": payload.callee_name.strip(),
        "mobile_number": number,
        "timezone": payload.timezone,
        "custom_data": {k: str(v) for k, v in custom.items() if v is not None},
        "retry_config": hunar_client.default_retry_config(),
        "guardrails": {
            "allowed_days": ["MON", "TUE", "WED", "THU", "FRI", "SAT"],
            "earliest_call_time": "09:00",
            "last_call_time": "20:00",
        },
    }
    callbacks = hunar_client.callback_config()
    if callbacks:
        remote_body["callback_config"] = callbacks
    if payload.from_phone_number:
        remote_body["from_phone_number"] = payload.from_phone_number

    remote = await hunar_client.create_call(remote_body)
    row = VoiceCall(
        hunar_call_id=str((remote or {}).get("id") or ""),
        request_id=str((remote or {}).get("request_id") or ""),
        agent_id=agent.id,
        candidate_id=payload.candidate_id,
        job_id=payload.job_id,
        campaign_id=payload.campaign_id,
        worker_id=payload.worker_id,
        purpose=payload.purpose,
        callee_name=payload.callee_name.strip(),
        mobile_number=number,
        status=str((remote or {}).get("status") or "NOT_STARTED").upper(),
        custom_data=custom,
        raw=remote or {},
    )
    db.add(row)
    if cand and cand.status not in {"shortlisted", "hired", "rejected", "opted_out"}:
        cand.status = "calling"
    db.commit()
    db.refresh(row)
    return call_out(row)


@router.get("/{call_id}")
async def get_call(call_id: int, db: Session = Depends(get_db)):
    row = (
        db.query(VoiceCall)
        .options(joinedload(VoiceCall.candidate), joinedload(VoiceCall.agent))
        .filter(VoiceCall.id == call_id)
        .first()
    )
    if not row:
        raise HTTPException(404, "Call not found")
    # Sync live only when Hunar credentials exist; never fail read-only inspection when offline
    if row.hunar_call_id and settings.hunar_api_key:
        try:
            remote = await hunar_client.get_call(row.hunar_call_id)
            apply_hunar_call_payload(db, remote)
            db.refresh(row)
        except HTTPException as exc:
            logger.warning("Skipping live refresh for call %s: %s", call_id, exc.detail)
    return call_out(row)


@router.post("/{call_id}/refresh")
async def refresh_call(call_id: int, db: Session = Depends(get_db)):
    row = (
        db.query(VoiceCall)
        .options(joinedload(VoiceCall.candidate), joinedload(VoiceCall.agent))
        .filter(VoiceCall.id == call_id)
        .first()
    )
    if not row:
        raise HTTPException(404, "Call not found")
    if row.hunar_call_id:
        remote = await hunar_client.get_call(row.hunar_call_id)
        apply_hunar_call_payload(db, remote)
        db.refresh(row)
    return call_out(row)
