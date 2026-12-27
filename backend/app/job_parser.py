from __future__ import annotations

from collections import Counter
import re
from typing import Any

TITLE_HINTS = [
    "store manager",
    "warehouse associate",
    "delivery executive",
    "field sales",
    "customer support",
    "nurse",
    "security guard",
    "security supervisor",
    "data analyst",
    "software engineer",
    "recruiter",
    "operations executive",
    "rider",
    "picker",
    "packer",
    "team leader",
    "hr operations",
]

SKILL_HINTS = (
    "excel",
    "sales",
    "python",
    "sql",
    "hindi",
    "english",
    "driving",
    "inventory",
    "pos",
    "whatsapp",
    "negotiation",
    "first aid",
    "forklift",
    "security",
)

LANG_HINTS = (
    "hindi",
    "english",
    "tamil",
    "telugu",
    "kannada",
    "marathi",
    "bengali",
    "gujarati",
    "malayalam",
    "punjabi",
    "urdu",
)

CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "delhi ncr": "Delhi",
    "hyderabad": "Hyderabad",
    "chennai": "Chennai",
    "pune": "Pune",
    "kolkata": "Kolkata",
    "jaipur": "Jaipur",
    "ahmedabad": "Ahmedabad",
    "lucknow": "Lucknow",
    "noida": "Noida",
    "gurgaon": "Gurugram",
    "gurugram": "Gurugram",
    "kochi": "Kochi",
    "indore": "Indore",
    "nagpur": "Nagpur",
    "coimbatore": "Coimbatore",
    "patna": "Patna",
    "bhopal": "Bhopal",
    "chandigarh": "Chandigarh",
    "surat": "Surat",
}

STOPWORDS = {
    "with", "that", "this", "from", "have", "will", "your", "their", "about", "into",
    "must", "know", "need", "needs", "preferred", "required", "plus", "good", "strong",
    "years", "year", "basic", "role", "hiring", "looking", "candidate", "candidates",
    "comfortable", "work", "working", "team", "join", "experience", "should", "able",
    "open", "full", "time", "part", "more", "than", "also", "very", "well", "who",
    "for", "and", "the", "are", "our", "you", "they", "them",
}


def _contains_phrase(text: str, phrase: str) -> bool:
    pattern = r"\b" + re.escape(phrase) + r"\b"
    return bool(re.search(pattern, text))


def canonicalize_city(raw_city: str) -> str:
    cleaned = (raw_city or "").strip()
    if not cleaned:
        return ""
    lowered = cleaned.lower()
    if lowered in CITY_ALIASES:
        return CITY_ALIASES[lowered]
    for alias, canonical in CITY_ALIASES.items():
        if _contains_phrase(lowered, alias):
            return canonical
    return cleaned


def parse_job_description(text: str, title: str = "", location: str = "") -> dict[str, Any]:
    lowered = (text or "").lower()
    combined = f"{title} {lowered}".lower()

    found_titles = [t for t in TITLE_HINTS if _contains_phrase(combined, t)]
    # Word-boundary match prevents false positives like "pos" matching "position"
    skills = sorted({s for s in SKILL_HINTS if _contains_phrase(combined, s)})

    years = None
    year_match = re.search(r"(\d+)\+?\s*(?:years|yrs|yr)\b", lowered)
    if year_match:
        years = int(year_match.group(1))

    langs = [lang for lang in LANG_HINTS if _contains_phrase(combined, lang)]

    loc = canonicalize_city(location)
    if not loc:
        for alias in sorted(CITY_ALIASES.keys(), key=len, reverse=True):
            if _contains_phrase(lowered, alias):
                loc = CITY_ALIASES[alias]
                break

    shift_detected = None
    if re.search(r"\bnight\s+shifts?\b|\b24x7\b", lowered):
        shift_detected = "night/rotational"
    elif re.search(r"\bday\s+shifts?\b|\bmorning\s+shifts?\b", lowered):
        shift_detected = "day"

    tokens = [w for w in re.findall(r"[a-zA-Z]{3,}", combined) if w not in STOPWORDS]
    counts = Counter(tokens)
    keywords = [word for word, _ in counts.most_common(25)]

    return {
        "title_guess": title.strip() or (found_titles[0].title() if found_titles else "Open Role"),
        "location_guess": loc,
        "skills": skills,
        "min_years": years,
        "languages": langs,
        "shift": shift_detected,
        "must_haves": found_titles,
        "keywords": keywords,
    }
