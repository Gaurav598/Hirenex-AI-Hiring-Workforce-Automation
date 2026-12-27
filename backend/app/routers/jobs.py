from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db import get_db
from app.job_parser import canonicalize_city, parse_job_description
from app.models import Candidate, Job, OutreachCampaign
from app.schemas import JobCreate, JobUpdate
from app.serializers import job_out

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("")
def list_jobs(db: Session = Depends(get_db)):
    jobs = db.query(Job).order_by(Job.id.desc()).all()
    cand_counts = dict(
        db.query(Candidate.job_id, func.count(Candidate.id))
        .filter(Candidate.job_id.isnot(None))
        .group_by(Candidate.job_id)
        .all()
    )
    camp_counts = dict(
        db.query(OutreachCampaign.job_id, func.count(OutreachCampaign.id))
        .filter(OutreachCampaign.job_id.isnot(None))
        .group_by(OutreachCampaign.job_id)
        .all()
    )
    return [
        job_out(j, candidate_count=cand_counts.get(j.id, 0), campaign_count=camp_counts.get(j.id, 0))
        for j in jobs
    ]


@router.post("")
def create_job(payload: JobCreate, db: Session = Depends(get_db)):
    title = payload.title.strip()
    description = payload.description.strip()
    if not title or not description:
        raise HTTPException(400, "Title and description are required.")
    location = canonicalize_city(payload.location)
    parsed = parse_job_description(description, title, location)
    job = Job(
        title=title or parsed["title_guess"],
        company=payload.company.strip() or "Northline Logistics",
        location=location or parsed.get("location_guess") or "",
        description=description,
        employment_type=payload.employment_type,
        parsed=parsed,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job_out(job, candidate_count=0, campaign_count=0)


@router.get("/{job_id}")
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(404, "Job not found")
    cand_count = db.query(func.count(Candidate.id)).filter(Candidate.job_id == job_id).scalar() or 0
    camp_count = db.query(func.count(OutreachCampaign.id)).filter(OutreachCampaign.job_id == job_id).scalar() or 0
    return job_out(job, candidate_count=cand_count, campaign_count=camp_count)


@router.patch("/{job_id}")
def update_job(job_id: int, payload: JobUpdate, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(404, "Job not found")
    data = payload.model_dump(exclude_unset=True)
    if "title" in data and data["title"] is not None:
        job.title = data["title"].strip()
    if "company" in data and data["company"] is not None:
        job.company = data["company"].strip()
    if "location" in data and data["location"] is not None:
        job.location = canonicalize_city(data["location"])
    if "description" in data and data["description"] is not None:
        job.description = data["description"].strip()
    if "employment_type" in data and data["employment_type"] is not None:
        job.employment_type = data["employment_type"]
    job.parsed = parse_job_description(job.description, job.title, job.location)
    db.commit()
    db.refresh(job)
    cand_count = db.query(func.count(Candidate.id)).filter(Candidate.job_id == job_id).scalar() or 0
    camp_count = db.query(func.count(OutreachCampaign.id)).filter(OutreachCampaign.job_id == job_id).scalar() or 0
    return job_out(job, candidate_count=cand_count, campaign_count=camp_count)


@router.delete("/{job_id}")
def delete_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(404, "Job not found")
    db.query(Candidate).filter(Candidate.job_id == job_id).update({Candidate.job_id: None})
    db.query(OutreachCampaign).filter(OutreachCampaign.job_id == job_id).update({OutreachCampaign.job_id: None})
    db.delete(job)
    db.commit()
    return {"ok": True, "deleted_id": job_id}
