import csv
from datetime import datetime, timezone
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app import hunar_client
from app.call_sync import apply_hunar_call_payload
from app.db import get_db
from app.models import AttendanceEvent, Site, VoiceAgent, VoiceCall, Worker
from app.schemas import AttendanceMark, AttendanceVoice
from app.security import csv_safe_cell, is_demo_phone, normalize_phone
from app.serializers import call_out, event_out, site_out, worker_out

router = APIRouter(prefix="/api/attendance", tags=["attendance"])


def _utc_today_start() -> datetime:
    now = datetime.now(timezone.utc)
    return datetime(now.year, now.month, now.day)


@router.get("/sites")
def list_sites(q: str | None = None, city: str | None = None, db: Session = Depends(get_db)):
    today = _utc_today_start()
    query = db.query(Site).order_by(Site.id)
    if city and city.strip():
        query = query.filter(Site.city.ilike(city.strip()))
    if q and q.strip():
        needle = f"%{q.strip()}%"
        query = query.filter(or_(Site.code.ilike(needle), Site.name.ilike(needle), Site.city.ilike(needle)))
    sites = query.all()

    # Single GROUP BY queries eliminate the old 200+ query N+1 loop
    headcounts = dict(
        db.query(Worker.site_id, func.count(Worker.id))
        .group_by(Worker.site_id)
        .all()
    )
    present_counts = dict(
        db.query(AttendanceEvent.site_id, func.count(func.distinct(AttendanceEvent.worker_id)))
        .filter(
            AttendanceEvent.created_at >= today,
            AttendanceEvent.status.in_(["present", "late"]),
        )
        .group_by(AttendanceEvent.site_id)
        .all()
    )
    return [
        site_out(site, present=present_counts.get(site.id, 0), headcount=headcounts.get(site.id, 0))
        for site in sites
    ]


@router.get("/sites/{site_id}")
def get_site(site_id: int, db: Session = Depends(get_db)):
    today = _utc_today_start()
    site = db.query(Site).filter(Site.id == site_id).first()
    if not site:
        raise HTTPException(404, "Site not found")
    workers = db.query(Worker).filter(Worker.site_id == site_id).order_by(Worker.id).all()
    present_today = (
        db.query(func.count(func.distinct(AttendanceEvent.worker_id)))
        .filter(
            AttendanceEvent.site_id == site_id,
            AttendanceEvent.created_at >= today,
            AttendanceEvent.status.in_(["present", "late"]),
        )
        .scalar()
        or 0
    )
    events = (
        db.query(AttendanceEvent)
        .options(joinedload(AttendanceEvent.worker))
        .filter(AttendanceEvent.site_id == site_id)
        .order_by(AttendanceEvent.id.desc())
        .limit(50)
        .all()
    )
    return {
        **site_out(site, present=present_today, headcount=len(workers)),
        "workers": [worker_out(w, include_site=False) for w in workers],
        "recent_events": [event_out(e, include_site=False) for e in events],
    }


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    today = _utc_today_start()
    workers = db.query(func.count(Worker.id)).scalar() or 0
    sites = db.query(func.count(Site.id)).scalar() or 0
    marked = (
        db.query(func.count(func.distinct(AttendanceEvent.worker_id)))
        .filter(AttendanceEvent.created_at >= today)
        .scalar()
        or 0
    )
    present = (
        db.query(func.count(func.distinct(AttendanceEvent.worker_id)))
        .filter(AttendanceEvent.created_at >= today, AttendanceEvent.status.in_(["present", "late"]))
        .scalar()
        or 0
    )
    needs_review = (
        db.query(func.count(func.distinct(AttendanceEvent.worker_id)))
        .filter(AttendanceEvent.created_at >= today, AttendanceEvent.status == "needs_review")
        .scalar()
        or 0
    )
    by_method = (
        db.query(AttendanceEvent.method, func.count(AttendanceEvent.id))
        .filter(AttendanceEvent.created_at >= today)
        .group_by(AttendanceEvent.method)
        .all()
    )
    by_status = (
        db.query(AttendanceEvent.status, func.count(func.distinct(AttendanceEvent.worker_id)))
        .filter(AttendanceEvent.created_at >= today)
        .group_by(AttendanceEvent.status)
        .all()
    )
    cities = [row[0] for row in db.query(func.distinct(Site.city)).order_by(Site.city).all()]
    return {
        "sites": sites,
        "workers": workers,
        "marked_today": marked,
        "present_today": present,
        "needs_review_today": needs_review,
        "missing_today": max(workers - present, 0),
        "attendance_pct": round((present / workers) * 100, 1) if workers else 0.0,
        "by_method": {k: v for k, v in by_method},
        "by_status": {k: v for k, v in by_status},
        "cities": cities,
    }


@router.get("/export")
def export_attendance_csv(site_id: int | None = None, db: Session = Depends(get_db)):
    today = _utc_today_start()
    query = (
        db.query(AttendanceEvent)
        .options(joinedload(AttendanceEvent.worker), joinedload(AttendanceEvent.site))
        .filter(AttendanceEvent.created_at >= today)
        .order_by(AttendanceEvent.id.desc())
    )
    if site_id is not None:
        query = query.filter(AttendanceEvent.site_id == site_id)
    events = query.all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Event ID", "Timestamp (UTC)", "Site Code", "City", "Employee Code", "Worker Name", "Shift", "Method", "Status", "Identity Verified", "Notes"])
    for ev in events:
        writer.writerow([
            csv_safe_cell(ev.id),
            csv_safe_cell(ev.created_at.isoformat() if ev.created_at else ""),
            csv_safe_cell(ev.site.code if ev.site else ""),
            csv_safe_cell(ev.site.city if ev.site else ""),
            csv_safe_cell(ev.worker.employee_code if ev.worker else ""),
            csv_safe_cell(ev.worker.name if ev.worker else ""),
            csv_safe_cell(ev.worker.shift if ev.worker else ""),
            csv_safe_cell(ev.method),
            csv_safe_cell(ev.status),
            csv_safe_cell(ev.identity_verified),
            csv_safe_cell(ev.notes),
        ])
    buf.seek(0)
    filename = f"attendance-{today.strftime('%Y-%m-%d')}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/mark")
def mark(payload: AttendanceMark, db: Session = Depends(get_db)):
    worker = None
    if payload.worker_id:
        worker = db.query(Worker).filter(Worker.id == payload.worker_id).first()
    elif payload.employee_code:
        worker = db.query(Worker).filter(Worker.employee_code == payload.employee_code.strip().upper()).first()
    else:
        raise HTTPException(400, "Provide worker_id or employee_code.")
    if not worker:
        raise HTTPException(404, "Worker not found")

    identity_verified = "unknown"
    if payload.method in {"ivr", "landline_ivr"}:
        if not payload.spoken_pin or not payload.spoken_pin.strip():
            raise HTTPException(400, "Spoken PIN is required for landline/IVR check-in.")
        if payload.spoken_pin.strip() != worker.spoken_pin:
            raise HTTPException(401, "Spoken PIN did not match. Supervisor confirmation required.")
        identity_verified = "yes"
    elif payload.spoken_pin and payload.spoken_pin.strip():
        if payload.spoken_pin.strip() != worker.spoken_pin:
            raise HTTPException(401, "Spoken PIN did not match. Supervisor confirmation required.")
        identity_verified = "yes"

    # Idempotency check if hunar_call_id is supplied
    if payload.hunar_call_id:
        existing = db.query(AttendanceEvent).filter(AttendanceEvent.hunar_call_id == payload.hunar_call_id).first()
        if existing:
            return event_out(existing)

    event = AttendanceEvent(
        worker_id=worker.id,
        site_id=worker.site_id,
        method=payload.method,
        status=payload.status,
        notes=payload.notes.strip(),
        hunar_call_id=payload.hunar_call_id,
        identity_verified=identity_verified,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event_out(event)


@router.post("/voice-checkin")
async def voice_checkin(payload: AttendanceVoice, db: Session = Depends(get_db)):
    worker = db.query(Worker).options(joinedload(Worker.site)).filter(Worker.id == payload.worker_id).first()
    if not worker:
        raise HTTPException(404, "Worker not found")
    agent = None
    if payload.agent_id:
        agent = db.query(VoiceAgent).filter(VoiceAgent.id == payload.agent_id).first()
    if not agent:
        agent = db.query(VoiceAgent).filter(VoiceAgent.kind == "attendance").first()
    if not agent or not agent.hunar_agent_id:
        raise HTTPException(400, "Create the attendance Voice AI agent first.")

    raw_number = payload.mobile_number or (worker.site.landline if worker.site else "")
    number = normalize_phone(raw_number)
    if is_demo_phone(number):
        raise HTTPException(
            400,
            "Demo site landline cannot receive live Hunar calls. Enter a real consented mobile number to test Voice AI check-in.",
        )

    custom = {
        "candidate_name": worker.name,
        "job_role": worker.shift,
        "company": "Attendance desk",
        "location": worker.site.code if worker.site else "",
        "employee_code": worker.employee_code,
        "spoken_pin": worker.spoken_pin,
    }
    remote_body = {
        "agent_id": agent.hunar_agent_id,
        "callee_name": worker.name,
        "mobile_number": number,
        "timezone": "Asia/Kolkata",
        "custom_data": custom,
        "retry_config": hunar_client.default_retry_config(),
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
        worker_id=worker.id,
        purpose="attendance",
        callee_name=worker.name,
        mobile_number=number,
        status=str((remote or {}).get("status") or "NOT_STARTED").upper(),
        custom_data=custom,
        raw=remote or {},
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    # If provider immediately returned a result payload, apply idempotently
    if (remote or {}).get("result"):
        apply_hunar_call_payload(db, remote)
        db.refresh(row)
    return call_out(row)
