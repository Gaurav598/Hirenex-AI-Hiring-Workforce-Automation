from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import settings
from app.security import normalize_phone, sanitize_external_url
from app.talent_graph import DEMO_PEOPLE, score_person_detailed

logger = logging.getLogger("hirynex.search")


def _extract_pdl_phone(row: dict[str, Any]) -> str:
    """Fix bug where a mobile_phone string could be indexed as [0] returning only '+'."""
    mobile = row.get("mobile_phone")
    if isinstance(mobile, str) and mobile.strip():
        return normalize_phone(mobile)
    phones = row.get("phone_numbers")
    if isinstance(phones, list):
        for entry in phones:
            if isinstance(entry, str) and entry.strip():
                return normalize_phone(entry)
    return ""


async def search_people_detailed(
    parsed_jd: dict[str, Any],
    provider: str = "auto",
    limit: int = 20,
) -> tuple[list[dict[str, Any]], str, str | None]:
    """Return (people, provider_used, fallback_reason)."""
    provider = (provider or "auto").lower()
    fallback_reasons: list[str] = []

    if provider in ("pdl", "auto"):
        if settings.pdl_api_key:
            live, err = await _search_pdl(parsed_jd, limit)
            if live:
                return live, "pdl", None
            fallback_reasons.append(err or "PDL returned no matches")
        elif provider == "pdl":
            fallback_reasons.append("PDL_API_KEY is not configured")

    if provider in ("apollo", "auto"):
        if settings.apollo_api_key:
            live, err = await _search_apollo(parsed_jd, limit)
            if live:
                return live, "apollo", "; ".join(fallback_reasons) or None
            fallback_reasons.append(err or "Apollo returned no matches")
        elif provider == "apollo":
            fallback_reasons.append("APOLLO_API_KEY is not configured")

    demo_people = _search_demo(parsed_jd, limit, used_provider="demo")
    reason = "; ".join(fallback_reasons) if fallback_reasons else None
    return demo_people, "demo", reason


async def search_people(parsed_jd: dict[str, Any], provider: str = "auto", limit: int = 20) -> list[dict[str, Any]]:
    people, _provider_used, _reason = await search_people_detailed(parsed_jd, provider=provider, limit=limit)
    return people


def _search_demo(parsed_jd: dict[str, Any], limit: int, used_provider: str) -> list[dict[str, Any]]:
    ranked = []
    for person in DEMO_PEOPLE:
        score, match_reasons = score_person_detailed(person, parsed_jd)
        item = {
            **person,
            "source": used_provider,
            "score": score,
            "match_reasons": match_reasons,
            "raw": {**person, "match_reasons": match_reasons},
        }
        ranked.append(item)
    ranked.sort(key=lambda p: p["score"], reverse=True)
    return ranked[:limit]


async def _search_pdl(parsed_jd: dict[str, Any], limit: int) -> tuple[list[dict[str, Any]], str | None]:
    must: list[dict[str, Any]] = []
    title = parsed_jd.get("title_guess")
    location = parsed_jd.get("location_guess")
    if title:
        must.append({"match": {"job_title": title}})
    if location:
        must.append({"match": {"location_name": location}})
    query = {"query": {"bool": {"must": must or [{"exists": {"field": "full_name"}}]}}, "size": limit}
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.peopledatalabs.com/v5/person/search",
                headers={"X-Api-Key": settings.pdl_api_key, "Content-Type": "application/json"},
                json=query,
            )
    except httpx.RequestError as exc:
        logger.warning("PDL search failed: %s", exc)
        return [], f"PDL request failed: {exc}"

    if response.status_code >= 400:
        logger.warning("PDL search HTTP %s", response.status_code)
        return [], f"PDL returned HTTP {response.status_code}"

    try:
        data = response.json()
    except ValueError:
        return [], "PDL returned invalid JSON"

    people = []
    for row in data.get("data") or []:
        person = {
            "full_name": (row.get("full_name") or "").strip(),
            "headline": row.get("job_title") or "",
            "location": row.get("location_name") or "",
            "phone": _extract_pdl_phone(row),
            "email": row.get("recommended_personal_email") or "",
            "skills": row.get("skills") or [],
            "profile_url": sanitize_external_url(row.get("linkedin_url")),
            "source": "pdl",
        }
        score, match_reasons = score_person_detailed(person, parsed_jd)
        person["score"] = score
        person["match_reasons"] = match_reasons
        person["raw"] = {**row, "match_reasons": match_reasons}
        if person["full_name"]:
            people.append(person)
    people.sort(key=lambda p: p["score"], reverse=True)
    return people, None


async def _search_apollo(parsed_jd: dict[str, Any], limit: int) -> tuple[list[dict[str, Any]], str | None]:
    payload = {
        "q_keywords": parsed_jd.get("title_guess") or "",
        "person_locations": [parsed_jd["location_guess"]] if parsed_jd.get("location_guess") else [],
        "page": 1,
        "per_page": limit,
    }
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.apollo.io/api/v1/mixed_people/search",
                headers={"X-Api-Key": settings.apollo_api_key, "Content-Type": "application/json"},
                json=payload,
            )
    except httpx.RequestError as exc:
        logger.warning("Apollo search failed: %s", exc)
        return [], f"Apollo request failed: {exc}"

    if response.status_code >= 400:
        logger.warning("Apollo search HTTP %s", response.status_code)
        return [], f"Apollo returned HTTP {response.status_code}"

    try:
        data = response.json()
    except ValueError:
        return [], "Apollo returned invalid JSON"

    people = []
    for row in data.get("people") or []:
        full_name = f"{row.get('first_name', '')} {row.get('last_name', '')}".strip()
        person = {
            "full_name": full_name,
            "headline": row.get("title") or "",
            "location": row.get("city") or "",
            "phone": "",
            "email": row.get("email") or "",
            "skills": [],
            "profile_url": sanitize_external_url(row.get("linkedin_url")),
            "source": "apollo",
        }
        score, match_reasons = score_person_detailed(person, parsed_jd)
        person["score"] = score
        person["match_reasons"] = match_reasons
        person["raw"] = {**row, "match_reasons": match_reasons}
        if person["full_name"]:
            people.append(person)
    people.sort(key=lambda p: p["score"], reverse=True)
    return people, None
