import csv
from datetime import datetime, timezone
import io

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import AttendanceEvent, Candidate, OutreachCampaign, OutreachMessage, Site, VoiceCall, Worker
from app.security import csv_safe_cell
from app.serializers import call_out, candidate_out

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _utc_today_start() -> datetime:
    now = datetime.now(timezone.utc)
    return datetime(now.year, now.month, now.day)


@router.get("")
def dashboard(purpose: str | None = None, db: Session = Depends(get_db)):
    calls_query = (
        db.query(VoiceCall)
        .options(joinedload(VoiceCall.candidate), joinedload(VoiceCall.agent))
        .order_by(VoiceCall.id.desc())
    )
    if purpose and purpose.strip() and purpose != "all":
        calls_query = calls_query.filter(VoiceCall.purpose == purpose.strip())
    calls = calls_query.limit(50).all()

    answers = []
    for call in calls:
        if call.result:
            answers.append(
                {
                    "call_id": call.id,
                    "purpose": call.purpose,
                    "person": call.callee_name,
                    "status": call.status,
                    "answers": call.result,
                    "recording_url": call_out(call)["recording_url"],
                }
            )

    # Efficient GROUP BY queries instead of loading all rows into memory
    pipeline = {
        k: v
        for k, v in db.query(Candidate.status, func.count(Candidate.id))
        .group_by(Candidate.status)
        .all()
    }
    calls_by_status = {
        k: v
        for k, v in db.query(VoiceCall.status, func.count(VoiceCall.id))
        .group_by(VoiceCall.status)
        .all()
    }
    messages_by_status = {
        k: v
        for k, v in db.query(OutreachMessage.status, func.count(OutreachMessage.id))
        .group_by(OutreachMessage.status)
        .all()
    }

    total_candidates = sum(pipeline.values())
    engaged_count = pipeline.get("engaged", 0) + pipeline.get("shortlisted", 0) + pipeline.get("hired", 0)
    avg_score = db.query(func.avg(Candidate.score)).scalar()
    campaigns_count = db.query(func.count(OutreachCampaign.id)).scalar() or 0

    today = _utc_today_start()
    total_sites = db.query(func.count(Site.id)).scalar() or 0
    total_workers = db.query(func.count(Worker.id)).scalar() or 0
    present_today = (
        db.query(func.count(func.distinct(AttendanceEvent.worker_id)))
        .filter(AttendanceEvent.created_at >= today, AttendanceEvent.status.in_(["present", "late"]))
        .scalar()
        or 0
    )

    recent_candidates = db.query(Candidate).order_by(Candidate.id.desc()).limit(20).all()

    return {
        "pipeline": pipeline,
        "calls_by_status": calls_by_status,
        "messages_by_status": messages_by_status,
        "kpis": {
            "total_candidates": total_candidates,
            "engaged_count": engaged_count,
            "conversion_rate": round((engaged_count / total_candidates) * 100, 1) if total_candidates else 0.0,
            "avg_score": round(float(avg_score), 1) if avg_score is not None else 0.0,
            "total_calls": sum(calls_by_status.values()),
            "campaigns_count": campaigns_count,
            "total_messages": sum(messages_by_status.values()),
            "sites": total_sites,
            "workers": total_workers,
            "present_today": present_today,
            "attendance_pct": round((present_today / total_workers) * 100, 1) if total_workers else 0.0,
        },
        "recent_calls": [call_out(c) for c in calls],
        "structured_answers": answers,
        "candidates": [candidate_out(c) for c in recent_candidates],
    }


@router.get("/export-candidates")
def export_candidates_csv(job_id: int | None = None, db: Session = Depends(get_db)):
    query = db.query(Candidate).order_by(Candidate.id.desc())
    if job_id is not None:
        query = query.filter(Candidate.job_id == job_id)
    rows = query.all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Job ID", "Full Name", "Phone", "Email", "Headline", "Location", "Skills", "Source", "Status", "Score", "Notes", "Created At"])
    for c in rows:
        writer.writerow([
            csv_safe_cell(c.id),
            csv_safe_cell(c.job_id or ""),
            csv_safe_cell(c.full_name),
            csv_safe_cell(c.phone),
            csv_safe_cell(c.email),
            csv_safe_cell(c.headline),
            csv_safe_cell(c.location),
            csv_safe_cell(", ".join(c.skills or [])),
            csv_safe_cell(c.source),
            csv_safe_cell(c.status),
            csv_safe_cell(c.score),
            csv_safe_cell(c.notes or ""),
            csv_safe_cell(c.created_at.isoformat() if c.created_at else ""),
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="hirynex-candidates.csv"'},
    )
