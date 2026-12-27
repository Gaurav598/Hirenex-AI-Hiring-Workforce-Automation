import logging
import smtplib
from email.message import EmailMessage

import httpx

from app.config import settings
from app.models import OutreachMessage

logger = logging.getLogger("hirynex.messaging")


def build_whatsapp_body(name: str, role: str, company: str, location: str) -> str:
    loc_text = f" in {location}" if location else ""
    return (
        f"Hi {name}, this is {company} hiring for {role}{loc_text}. "
        "A voice assistant may call you shortly. Reply YES if you are open to a 3-minute screening. "
        "Reply STOP to opt out."
    )


def build_email_body(name: str, role: str, company: str) -> str:
    return (
        f"Hello {name},\n\nWe matched your profile to {role} at {company}. "
        "Our voice hiring assistant will call to confirm interest and a few basic details.\n\n"
        "If this was a mistake, reply STOP or ignore this note.\n"
    )


def deliver_channel_detailed(channel: str, to_phone: str, to_email: str, body: str) -> tuple[str, str]:
    """Attempt live send when credentials exist; otherwise log as simulated.

    Returns (status, error_detail).
    """
    if channel == "whatsapp":
        if not (settings.twilio_account_sid and settings.twilio_auth_token and settings.twilio_whatsapp_from):
            return "simulated", ""
        if not to_phone:
            return "skipped_missing_contact", "Candidate has no phone number."
        try:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json"
            from_number = settings.twilio_whatsapp_from
            if not from_number.startswith("whatsapp:"):
                from_number = f"whatsapp:{from_number}"
            to_number = to_phone if to_phone.startswith("whatsapp:") else f"whatsapp:{to_phone}"
            response = httpx.post(
                url,
                auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                data={"From": from_number, "To": to_number, "Body": body},
                timeout=20,
            )
            if response.status_code >= 400:
                detail = f"Twilio HTTP {response.status_code}: {response.text[:300]}"
                logger.warning("WhatsApp delivery failed: %s", detail)
                return "failed", detail
            return "sent", ""
        except Exception as exc:
            logger.warning("WhatsApp delivery error: %s", exc)
            return "failed", str(exc)[:300]

    if channel == "email":
        if not settings.smtp_host:
            return "simulated", ""
        if not to_email:
            return "skipped_missing_contact", "Candidate has no email address."
        try:
            msg = EmailMessage()
            msg["Subject"] = "Role match — brief screening call"
            msg["From"] = settings.smtp_from or settings.smtp_user or "noreply@hirynex.local"
            msg["To"] = to_email
            msg.set_content(body)
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
                smtp.starttls()
                if settings.smtp_user:
                    smtp.login(settings.smtp_user, settings.smtp_password)
                smtp.send_message(msg)
            return "sent", ""
        except Exception as exc:
            logger.warning("Email delivery error: %s", exc)
            return "failed", str(exc)[:300]

    return "simulated", ""


def deliver_channel(channel: str, to_phone: str, to_email: str, body: str) -> str:
    status, _ = deliver_channel_detailed(channel, to_phone, to_email, body)
    return status


def queue_message(
    db,
    campaign_id: int,
    candidate_id: int,
    channel: str,
    body: str,
    status: str,
    error_detail: str = "",
) -> OutreachMessage:
    row = OutreachMessage(
        campaign_id=campaign_id,
        candidate_id=candidate_id,
        channel=channel,
        body=body,
        status=status,
        error_detail=error_detail,
    )
    db.add(row)
    return row
