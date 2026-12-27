from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db import get_db
from app.job_parser import parse_job_description
from app.models import Candidate, Job
from app.people_search import search_people_detailed
from app.schemas import SearchRequest
from app.security import normalize_phone, sanitize_external_url
from app.serializers import candidate_out

router = APIRouter(prefix="/api/search", tags=["search"])


@router.post("")
async def search(payload: SearchRequest, db: Session = Depends(get_db)):
    description = payload.description.strip()
    title = payload.title.strip()
    location = payload.location.strip()
    job = None
    if payload.job_id is not None:
        job = db.query(Job).filter(Job.id == payload.job_id).first()
        if not job:
            raise HTTPException(404, "Job not found")
        description = description or job.description
        title = title or job.title
        location = location or job.location

    parsed = parse_job_description(description, title, location)
    people, provider_used, fallback_reason = await search_people_detailed(
        parsed, provider=payload.provider, limit=payload.limit
    )

    saved = []
    if payload.save_to_job and job:
        for person in people:
            phone = normalize_phone(person.get("phone"))
            email = (person.get("email") or "").strip().lower()
            full_name = person["full_name"].strip()
            filters = [Candidate.full_name.ilike(full_name)]
            if email:
                filters.append(Candidate.email == email)
            if phone:
                filters.append(Candidate.phone == phone)
            existing = (
                db.query(Candidate)
                .filter(Candidate.job_id == job.id, or_(*filters))
                .first()
            )
            if existing:
                # Refresh match score and reasons without overwriting manual status/notes
                existing.score = float(person.get("score") or existing.score)
                raw_copy = dict(existing.raw or {})
                raw_copy["match_reasons"] = person.get("match_reasons") or []
                existing.raw = raw_copy
                saved.append(candidate_out(existing))
                continue
            row = Candidate(
                job_id=job.id,
                full_name=full_name,
                phone=phone,
                email=email,
                headline=person.get("headline") or "",
                location=person.get("location") or "",
                skills=person.get("skills") or [],
                source=person.get("source") or "demo",
                profile_url=sanitize_external_url(person.get("profile_url")),
                raw=person.get("raw") or {**person, "match_reasons": person.get("match_reasons") or []},
                status="sourced",
                score=float(person.get("score") or 0),
            )
            db.add(row)
            db.flush()
            saved.append(candidate_out(row))
        db.commit()

    return {
        "parsed": parsed,
        "provider_used": provider_used,
        "fallback_reason": fallback_reason,
        "people": people,
        "saved": saved,
    }
