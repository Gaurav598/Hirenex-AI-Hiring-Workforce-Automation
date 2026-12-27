from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Candidate, Job, OutreachMessage, VoiceCall
from app.schemas import CANDIDATE_STATUSES, CandidateBulkCreate, CandidateCreate, CandidateUpdate
from app.security import normalize_phone, sanitize_external_url
from app.serializers import candidate_out

router = APIRouter(prefix="/api/candidates", tags=["candidates"])


def _validate_status(status: str) -> str:
    clean = (status or "").strip().lower()
    if clean not in CANDIDATE_STATUSES:
        raise HTTPException(400, f"Invalid status '{status}'. Allowed: {', '.join(CANDIDATE_STATUSES)}")
    return clean


@router.get("")
def list_candidates(
    job_id: int | None = None,
    status: str | None = None,
    source: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Candidate).order_by(Candidate.id.desc())
    if job_id:
        query = query.filter(Candidate.job_id == job_id)
    if status:
        query = query.filter(Candidate.status == status.strip().lower())
    if source:
        query = query.filter(Candidate.source == source.strip().lower())
    if q and q.strip():
        needle = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Candidate.full_name.ilike(needle),
                Candidate.email.ilike(needle),
                Candidate.phone.ilike(needle),
                Candidate.headline.ilike(needle),
                Candidate.location.ilike(needle),
            )
        )
    return [candidate_out(c) for c in query.all()]


@router.get("/{candidate_id}")
def get_candidate(candidate_id: int, db: Session = Depends(get_db)):
    row = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not row:
        raise HTTPException(404, "Candidate not found")
    return candidate_out(row)


@router.post("")
def create_candidate(payload: CandidateCreate, db: Session = Depends(get_db)):
    if payload.job_id is not None and not db.query(Job.id).filter(Job.id == payload.job_id).first():
        raise HTTPException(404, "Job not found")
    data = payload.model_dump()
    data["full_name"] = data["full_name"].strip()
    data["phone"] = normalize_phone(data["phone"])
    data["email"] = (data["email"] or "").strip().lower()
    data["profile_url"] = sanitize_external_url(data["profile_url"])
    data["status"] = _validate_status(data["status"])
    row = Candidate(**data)
    db.add(row)
    db.commit()
    db.refresh(row)
    return candidate_out(row)


@router.post("/bulk")
def bulk_create_candidates(payload: CandidateBulkCreate, db: Session = Depends(get_db)):
    if payload.job_id is not None and not db.query(Job.id).filter(Job.id == payload.job_id).first():
        raise HTTPException(404, "Job not found")
    created: list[dict] = []
    skipped = 0
    errors: list[dict] = []
    for idx, item in enumerate(payload.candidates):
        try:
            full_name = item.full_name.strip()
            if not full_name:
                errors.append({"row": idx + 1, "error": "full_name is required"})
                continue
            target_job = item.job_id if item.job_id is not None else payload.job_id
            if target_job is not None and not db.query(Job.id).filter(Job.id == target_job).first():
                errors.append({"row": idx + 1, "error": f"job_id {target_job} not found"})
                continue
            phone = normalize_phone(item.phone)
            email = (item.email or "").strip().lower()
            # Deduplicate within same job by phone, email, or exact name
            dup_query = db.query(Candidate).filter(Candidate.job_id == target_job)
            filters = []
            if phone:
                filters.append(Candidate.phone == phone)
            if email:
                filters.append(Candidate.email == email)
            filters.append(Candidate.full_name.ilike(full_name))
            if dup_query.filter(or_(*filters)).first():
                skipped += 1
                continue
            row = Candidate(
                job_id=target_job,
                full_name=full_name,
                phone=phone,
                email=email,
                headline=item.headline.strip(),
                location=item.location.strip(),
                skills=item.skills,
                source=item.source or "csv_import",
                profile_url=sanitize_external_url(item.profile_url),
                status=_validate_status(item.status),
                score=item.score,
                notes=item.notes,
            )
            db.add(row)
            db.flush()
            created.append(candidate_out(row))
        except Exception as exc:
            errors.append({"row": idx + 1, "error": str(exc)})
    db.commit()
    return {"created_count": len(created), "skipped_duplicates": skipped, "errors": errors, "created": created}


@router.patch("/{candidate_id}")
def update_candidate(
    candidate_id: int,
    status: str | None = None,
    payload: CandidateUpdate | None = Body(default=None),
    db: Session = Depends(get_db),
):
    row = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not row:
        raise HTTPException(404, "Candidate not found")

    if payload is not None:
        data = payload.model_dump(exclude_unset=True)
        if "job_id" in data and data["job_id"] is not None:
            if not db.query(Job.id).filter(Job.id == data["job_id"]).first():
                raise HTTPException(404, "Job not found")
            row.job_id = data["job_id"]
        if "full_name" in data and data["full_name"] is not None:
            row.full_name = data["full_name"].strip()
        if "phone" in data and data["phone"] is not None:
            row.phone = normalize_phone(data["phone"])
        if "email" in data and data["email"] is not None:
            row.email = data["email"].strip().lower()
        if "headline" in data and data["headline"] is not None:
            row.headline = data["headline"].strip()
        if "location" in data and data["location"] is not None:
            row.location = data["location"].strip()
        if "skills" in data and data["skills"] is not None:
            row.skills = data["skills"]
        if "status" in data and data["status"] is not None:
            row.status = _validate_status(data["status"])
        if "score" in data and data["score"] is not None:
            row.score = data["score"]
        if "notes" in data and data["notes"] is not None:
            row.notes = data["notes"]
    # Backward compatibility with legacy ?status=... query param
    if status is not None and (payload is None or payload.status is None):
        row.status = _validate_status(status)

    db.commit()
    db.refresh(row)
    return candidate_out(row)


@router.delete("/{candidate_id}")
def delete_candidate(candidate_id: int, db: Session = Depends(get_db)):
    row = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not row:
        raise HTTPException(404, "Candidate not found")
    db.query(VoiceCall).filter(VoiceCall.candidate_id == candidate_id).update({VoiceCall.candidate_id: None})
    db.query(OutreachMessage).filter(OutreachMessage.candidate_id == candidate_id).update({OutreachMessage.candidate_id: None})
    db.delete(row)
    db.commit()
    return {"ok": True, "deleted_id": candidate_id}
