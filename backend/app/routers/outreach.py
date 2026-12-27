import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app import hunar_client
from app.db import get_db
from app.messaging import build_email_body, build_whatsapp_body, deliver_channel_detailed, queue_message
from app.models import Candidate, Job, OutreachCampaign, OutreachMessage, VoiceAgent, VoiceCall
from app.schemas import OutreachLaunch
from app.security import is_demo_phone
from app.serializers import call_out, campaign_out, message_out

logger = logging.getLogger("hirynex.outreach")
router = APIRouter(prefix="/api/outreach", tags=["outreach"])


@router.get("")
def list_campaigns(db: Session = Depends(get_db)):
    rows = (
        db.query(OutreachCampaign)
        .options(joinedload(OutreachCampaign.calls), joinedload(OutreachCampaign.messages))
        .order_by(OutreachCampaign.id.desc())
        .all()
    )
    return [campaign_out(c) for c in rows]


@router.get("/{campaign_id}")
def get_campaign(campaign_id: int, db: Session = Depends(get_db)):
    row = (
        db.query(OutreachCampaign)
        .options(
            joinedload(OutreachCampaign.calls).joinedload(VoiceCall.candidate),
            joinedload(OutreachCampaign.messages).joinedload(OutreachMessage.candidate),
        )
        .filter(OutreachCampaign.id == campaign_id)
        .first()
    )
    if not row:
        raise HTTPException(404, "Campaign not found")
    return {
        **campaign_out(row),
        "calls": [call_out(c) for c in row.calls],
        "messages": [message_out(m) for m in row.messages],
    }


@router.post("/launch")
async def launch(payload: OutreachLaunch, db: Session = Depends(get_db)):
    channels = list(dict.fromkeys(payload.channels))
    if not channels:
        raise HTTPException(400, "Select at least one outreach channel.")

    job = db.query(Job).filter(Job.id == payload.job_id).first()
    if not job:
        raise HTTPException(404, "Job not found")

    agent = None
    if payload.agent_id:
        agent = db.query(VoiceAgent).filter(VoiceAgent.id == payload.agent_id).first()
        if not agent:
            raise HTTPException(404, "Voice agent not found")
    if not agent:
        agent = db.query(VoiceAgent).filter(VoiceAgent.kind == "outreach").first()
    if "voice" in channels and (not agent or not agent.hunar_agent_id):
        raise HTTPException(400, "Create a Hunar outreach agent before launching voice reachout.")

    unique_ids = list(dict.fromkeys(payload.candidate_ids))
    candidates = db.query(Candidate).filter(Candidate.id.in_(unique_ids)).all()
    if not candidates:
        raise HTTPException(400, "No candidates selected")

    if "voice" in channels and any(c.source == "demo" or is_demo_phone(c.phone) for c in candidates):
        raise HTTPException(
            400,
            "Demo candidates or candidates without valid phone numbers cannot receive live calls. Add real, consented candidates or uncheck voice.",
        )

    campaign = OutreachCampaign(
        job_id=job.id,
        name=f"{job.title} reachout",
        agent_id=agent.id if agent else None,
        channels=channels,
        status="running",
    )
    db.add(campaign)
    db.commit()
    db.refresh(campaign)

    calls_placed = 0
    calls_failed = 0
    messages_sent = 0
    messages_simulated = 0
    messages_failed = 0
    skipped_opted_out = 0
    errors: list[dict] = []

    for cand in candidates:
        if cand.status == "opted_out":
            skipped_opted_out += 1
            errors.append({"candidate_id": cand.id, "candidate_name": cand.full_name, "channel": "all", "error": "Skipped: candidate opted out."})
            continue

        # Never downgrade candidates already further along in the pipeline
        if cand.status in {"new", "sourced", "no_answer"}:
            cand.status = "contacted"

        if "whatsapp" in channels:
            body = build_whatsapp_body(cand.full_name, job.title, job.company, job.location)
            if cand.source == "demo":
                msg_status, err = ("simulated", "") if cand.phone else ("simulated", "Demo profile (no phone)")
            else:
                msg_status, err = deliver_channel_detailed("whatsapp", cand.phone, cand.email, body)
            queue_message(db, campaign.id, cand.id, "whatsapp", body, msg_status, err)
            if msg_status == "sent":
                messages_sent += 1
            elif msg_status == "simulated":
                messages_simulated += 1
            else:
                messages_failed += 1
                errors.append({"candidate_id": cand.id, "candidate_name": cand.full_name, "channel": "whatsapp", "error": err})

        if "email" in channels:
            body = build_email_body(cand.full_name, job.title, job.company)
            if cand.source == "demo":
                msg_status, err = "simulated", ""
            else:
                msg_status, err = deliver_channel_detailed("email", cand.phone, cand.email, body)
            queue_message(db, campaign.id, cand.id, "email", body, msg_status, err)
            if msg_status == "sent":
                messages_sent += 1
            elif msg_status == "simulated":
                messages_simulated += 1
            else:
                messages_failed += 1
                errors.append({"candidate_id": cand.id, "candidate_name": cand.full_name, "channel": "email", "error": err})

        if "voice" in channels and agent:
            custom = {
                "candidate_name": cand.full_name,
                "job_role": job.title,
                "company": job.company,
                "location": job.location or "",
            }
            remote_body = {
                "agent_id": agent.hunar_agent_id,
                "callee_name": cand.full_name,
                "mobile_number": cand.phone,
                "timezone": "Asia/Kolkata",
                "custom_data": custom,
                "retry_config": hunar_client.default_retry_config(),
            }
            callbacks = hunar_client.callback_config()
            if callbacks:
                remote_body["callback_config"] = callbacks
            if payload.from_phone_number:
                remote_body["from_phone_number"] = payload.from_phone_number
            try:
                remote = await hunar_client.create_call(remote_body)
                db.add(
                    VoiceCall(
                        hunar_call_id=str((remote or {}).get("id") or ""),
                        request_id=str((remote or {}).get("request_id") or ""),
                        agent_id=agent.id,
                        candidate_id=cand.id,
                        job_id=job.id,
                        campaign_id=campaign.id,
                        purpose="outreach",
                        callee_name=cand.full_name,
                        mobile_number=cand.phone,
                        status=str((remote or {}).get("status") or "NOT_STARTED").upper(),
                        custom_data=custom,
                        raw=remote or {},
                    )
                )
                calls_placed += 1
            except HTTPException as exc:
                err_msg = str(exc.detail)
                logger.warning("Outreach voice call failed for candidate %s: %s", cand.id, err_msg)
                db.add(
                    VoiceCall(
                        agent_id=agent.id,
                        candidate_id=cand.id,
                        job_id=job.id,
                        campaign_id=campaign.id,
                        purpose="outreach",
                        callee_name=cand.full_name,
                        mobile_number=cand.phone,
                        status="FAILED",
                        error_detail=err_msg,
                        custom_data=custom,
                    )
                )
                calls_failed += 1
                errors.append({"candidate_id": cand.id, "candidate_name": cand.full_name, "channel": "voice", "error": err_msg})

    total_ok = calls_placed + messages_sent + messages_simulated
    total_fail = calls_failed + messages_failed
    if total_fail > 0 and total_ok > 0:
        campaign.status = "partial"
    elif total_fail > 0 and total_ok == 0:
        campaign.status = "failed"
    elif calls_placed > 0:
        campaign.status = "running"
    else:
        campaign.status = "completed"

    db.commit()
    db.refresh(campaign)
    campaign = (
        db.query(OutreachCampaign)
        .options(joinedload(OutreachCampaign.calls), joinedload(OutreachCampaign.messages))
        .filter(OutreachCampaign.id == campaign.id)
        .first()
    )
    return {
        **campaign_out(campaign),
        "calls_placed": calls_placed,
        "calls_failed": calls_failed,
        "messages_sent": messages_sent,
        "messages_simulated": messages_simulated,
        "messages_failed": messages_failed,
        "skipped_opted_out": skipped_opted_out,
        "errors": errors,
        "candidates": len(candidates),
    }
