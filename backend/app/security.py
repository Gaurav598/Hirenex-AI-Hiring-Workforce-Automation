from __future__ import annotations

import hashlib
import hmac
import re
from urllib.parse import urlparse

from fastapi import HTTPException, Request

from app.config import settings

PHONE_CLEAN_RE = re.compile(r"[^\d+]")
DEMO_PHONE_PREFIXES = ("DEMO-", "PLACEHOLDER-", "FAKE-")


def normalize_phone(raw: str | None) -> str:
    """Normalize phone strings while preserving explicit demo placeholders."""
    value = (raw or "").strip()
    if not value:
        return ""
    if value.upper().startswith(DEMO_PHONE_PREFIXES):
        return value
    cleaned = PHONE_CLEAN_RE.sub("", value)
    if cleaned.startswith("00") and len(cleaned) > 4:
        cleaned = "+" + cleaned[2:]
    elif not cleaned.startswith("+") and len(cleaned) == 10 and cleaned.isdigit():
        cleaned = "+91" + cleaned
    elif not cleaned.startswith("+") and len(cleaned) == 12 and cleaned.startswith("91"):
        cleaned = "+" + cleaned
    return cleaned


def is_demo_phone(phone: str | None) -> bool:
    value = (phone or "").strip().upper()
    return not value or value.startswith(DEMO_PHONE_PREFIXES)


def sanitize_external_url(url: str | None) -> str:
    """Allow only http/https URLs to avoid javascript: or data: links."""
    value = (url or "").strip()
    if not value:
        return ""
    parsed = urlparse(value)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return value
    return ""


def _extract_token(request: Request) -> str:
    api_key = request.headers.get("X-API-Key", "").strip()
    if api_key:
        return api_key
    auth = request.headers.get("Authorization", "").strip()
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return ""


def require_api_auth(request: Request) -> None:
    """Optional API token enforcement; open only when API_AUTH_TOKEN is unset."""
    expected = settings.api_auth_token.strip()
    if not expected:
        return
    provided = _extract_token(request)
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Unauthorized: valid API token required.")


def verify_hunar_webhook_signature(raw_body: bytes, request: Request) -> None:
    """Verify HMAC-SHA256 webhook signature when HUNAR_WEBHOOK_SECRET is configured."""
    secret = settings.hunar_webhook_secret.strip()
    if not secret:
        return
    sig_header = (
        request.headers.get("X-Hunar-Signature")
        or request.headers.get("X-Webhook-Signature")
        or ""
    ).strip()
    if not sig_header:
        raise HTTPException(status_code=401, detail="Missing webhook signature header.")
    provided = sig_header.removeprefix("sha256=").strip().lower()
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid webhook signature.")


def csv_safe_cell(value: object) -> str:
    """Prevent CSV formula injection in Excel/Sheets exports."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text
