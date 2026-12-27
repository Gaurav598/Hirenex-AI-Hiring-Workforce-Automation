from sqlalchemy.orm import Session

from app.models import AttendanceEvent, Candidate, VoiceCall, Worker
from app.security import sanitize_external_url

TERMINAL_STATUSES = {"COMPLETED", "NOT_CONNECTED", "CANCELLED", "FAILED"}
PROTECTED_CANDIDATE_STATUSES = {"shortlisted", "hired", "rejected", "opted_out"}


def map_candidate_status_from_result(result: dict) -> str:
    interested = str((result or {}).get("interested") or "").strip().lower()
    rec = str((result or {}).get("recommendation") or (result or {}).get("next_step") or "").strip().lower()
    unknown = interested in {"", "unknown", "not available", "n/a", "-", "na"}
    if not unknown and ("not interest" in interested or interested in {"no", "not interested"}):
        return "not_interested"
    if rec in {"reject", "do_not_contact"}:
        return "not_interested"
    if rec in {"hire_now", "screen"} or (not unknown and ("yes" in interested or "interest" in interested)):
        return "engaged"
    return "contacted"


def apply_hunar_call_payload(db: Session, payload: dict) -> VoiceCall | None:
    hunar_id = str(payload.get("id") or payload.get("call_id") or "").strip()
    if not hunar_id:
        return None
    call = db.query(VoiceCall).filter(VoiceCall.hunar_call_id == hunar_id).first()
    if not call:
        return None

    if payload.get("status"):
        call.status = str(payload["status"]).upper()
    if isinstance(payload.get("result"), dict):
        call.result = payload["result"]
    if payload.get("recording_url"):
        call.recording_url = sanitize_external_url(str(payload["recording_url"]))
    call.raw = payload

    if call.candidate_id:
        cand = db.query(Candidate).filter(Candidate.id == call.candidate_id).first()
        if cand and cand.status not in PROTECTED_CANDIDATE_STATUSES:
            status = str(call.status or "").upper()
            if status in {"INITIATED", "RINGING", "SCHEDULED", "NOT_STARTED"}:
                cand.status = "calling"
            elif status == "IN_PROGRESS":
                cand.status = "on_call"
            elif status in {"NOT_CONNECTED", "CANCELLED", "FAILED"}:
                cand.status = "no_answer"
            elif status == "COMPLETED":
                cand.status = map_candidate_status_from_result(call.result) if call.result else "contacted"

    if call.purpose == "attendance" and call.result:
        code = str((call.result or {}).get("employee_code") or "").strip()
        worker = call.worker
        if not worker and code:
            worker = db.query(Worker).filter(Worker.employee_code == code).first()
        if worker:
            verified_raw = str((call.result or {}).get("identity_verified") or "unknown").strip().lower()
            is_unverified = verified_raw in {"no", "false", "0", "failed", "mismatch", "unverified"}
            identity_flag = "no" if is_unverified else ("yes" if verified_raw in {"yes", "true", "1", "verified"} else "unknown")

            raw_status = str((call.result or {}).get("attendance_status") or "present").strip().lower()
            if raw_status not in {"present", "late", "absent", "leave", "needs_review"}:
                raw_status = "present"
            # Do not blindly mark worker present if Voice AI flagged failed identity verification
            final_status = "needs_review" if is_unverified else raw_status
            notes = str((call.result or {}).get("notes") or "")

            # Idempotent upsert keyed on hunar_call_id to avoid duplicate rows on webhook retries or polling
            existing_event = (
                db.query(AttendanceEvent)
                .filter(AttendanceEvent.hunar_call_id == call.hunar_call_id)
                .first()
                if call.hunar_call_id
                else None
            )
            if existing_event:
                existing_event.worker_id = worker.id
                existing_event.site_id = worker.site_id
                existing_event.status = final_status
                existing_event.identity_verified = identity_flag
                if notes:
                    existing_event.notes = notes
            else:
                db.add(
                    AttendanceEvent(
                        worker_id=worker.id,
                        site_id=worker.site_id,
                        method="voice",
                        status=final_status,
                        notes=notes,
                        hunar_call_id=call.hunar_call_id,
                        identity_verified=identity_flag,
                    )
                )

    db.commit()
    db.refresh(call)
    return call
