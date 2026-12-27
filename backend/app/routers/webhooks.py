import json

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.call_sync import apply_hunar_call_payload
from app.db import get_db
from app.security import verify_hunar_webhook_signature

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


@router.post("/hunar")
async def hunar_webhook(request: Request, db: Session = Depends(get_db)):
    raw_body = await request.body()
    verify_hunar_webhook_signature(raw_body, request)
    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(400, "Invalid JSON payload") from exc
    if not isinstance(payload, dict):
        raise HTTPException(400, "Webhook payload must be a JSON object")
    nested = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    call = apply_hunar_call_payload(db, nested)
    return {"ok": True, "matched": bool(call), "call_id": call.id if call else None}
