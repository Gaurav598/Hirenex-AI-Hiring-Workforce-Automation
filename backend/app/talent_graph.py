from __future__ import annotations

import re
from typing import Any

DEMO_PEOPLE: list[dict[str, Any]] = [
    {
        "full_name": "Ravi Kumar",
        "headline": "Warehouse Associate",
        "location": "Bengaluru",
        "phone": "",
        "email": "ravi.kumar.demo@example.com",
        "skills": ["inventory", "forklift", "hindi", "english"],
        "profile_url": "https://example.com/ravi-kumar",
    },
    {
        "full_name": "Sneha Iyer",
        "headline": "Store Manager",
        "location": "Chennai",
        "phone": "",
        "email": "sneha.iyer.demo@example.com",
        "skills": ["pos", "excel", "tamil", "english", "inventory"],
        "profile_url": "https://example.com/sneha-iyer",
    },
    {
        "full_name": "Amit Sharma",
        "headline": "Field Sales Executive",
        "location": "Delhi",
        "phone": "",
        "email": "amit.sharma.demo@example.com",
        "skills": ["sales", "negotiation", "hindi", "english"],
        "profile_url": "https://example.com/amit-sharma",
    },
    {
        "full_name": "Fatima Khan",
        "headline": "Customer Support Associate",
        "location": "Hyderabad",
        "phone": "",
        "email": "fatima.khan.demo@example.com",
        "skills": ["english", "hindi", "whatsapp", "excel"],
        "profile_url": "https://example.com/fatima-khan",
    },
    {
        "full_name": "Joseph D'Souza",
        "headline": "Delivery Executive",
        "location": "Mumbai",
        "phone": "",
        "email": "joseph.dsouza.demo@example.com",
        "skills": ["driving", "english", "hindi"],
        "profile_url": "https://example.com/joseph-dsouza",
    },
    {
        "full_name": "Priya Nair",
        "headline": "Nurse",
        "location": "Kochi",
        "phone": "",
        "email": "priya.nair.demo@example.com",
        "skills": ["first aid", "english", "malayalam"],
        "profile_url": "https://example.com/priya-nair",
    },
    {
        "full_name": "Mohammed Irfan",
        "headline": "Security Supervisor",
        "location": "Pune",
        "phone": "",
        "email": "irfan.demo@example.com",
        "skills": ["security", "hindi", "marathi"],
        "profile_url": "https://example.com/irfan",
    },
    {
        "full_name": "Ananya Rao",
        "headline": "Data Analyst",
        "location": "Bengaluru",
        "phone": "",
        "email": "ananya.rao.demo@example.com",
        "skills": ["python", "sql", "excel", "english"],
        "profile_url": "https://example.com/ananya-rao",
    },
    {
        "full_name": "Karan Mehta",
        "headline": "Software Engineer",
        "location": "Gurugram",
        "phone": "",
        "email": "karan.mehta.demo@example.com",
        "skills": ["python", "sql", "english"],
        "profile_url": "https://example.com/karan-mehta",
    },
    {
        "full_name": "Lakshmi Reddy",
        "headline": "Operations Executive",
        "location": "Hyderabad",
        "phone": "",
        "email": "lakshmi.reddy.demo@example.com",
        "skills": ["excel", "inventory", "telugu", "english"],
        "profile_url": "https://example.com/lakshmi-reddy",
    },
    {
        "full_name": "Vikram Singh",
        "headline": "Team Leader - Warehouse",
        "location": "Jaipur",
        "phone": "",
        "email": "vikram.singh.demo@example.com",
        "skills": ["inventory", "excel", "hindi"],
        "profile_url": "https://example.com/vikram-singh",
    },
    {
        "full_name": "Meera Joshi",
        "headline": "Recruiter",
        "location": "Pune",
        "phone": "",
        "email": "meera.joshi.demo@example.com",
        "skills": ["excel", "english", "hindi", "whatsapp"],
        "profile_url": "https://example.com/meera-joshi",
    },
    {
        "full_name": "Arjun Patel",
        "headline": "Rider / Delivery Partner",
        "location": "Ahmedabad",
        "phone": "",
        "email": "arjun.patel.demo@example.com",
        "skills": ["driving", "gujarati", "hindi"],
        "profile_url": "https://example.com/arjun-patel",
    },
    {
        "full_name": "Nisha Verma",
        "headline": "Picker Packer",
        "location": "Noida",
        "phone": "",
        "email": "nisha.verma.demo@example.com",
        "skills": ["inventory", "hindi", "english"],
        "profile_url": "https://example.com/nisha-verma",
    },
    {
        "full_name": "Suresh Babu",
        "headline": "Customer Support Team Lead",
        "location": "Chennai",
        "phone": "",
        "email": "suresh.babu.demo@example.com",
        "skills": ["english", "tamil", "excel"],
        "profile_url": "https://example.com/suresh-babu",
    },
    {
        "full_name": "Pooja Das",
        "headline": "Field Sales",
        "location": "Kolkata",
        "phone": "",
        "email": "pooja.das.demo@example.com",
        "skills": ["sales", "bengali", "hindi", "negotiation"],
        "profile_url": "https://example.com/pooja-das",
    },
    {
        "full_name": "Rohit Yadav",
        "headline": "Warehouse Associate",
        "location": "Lucknow",
        "phone": "",
        "email": "rohit.yadav.demo@example.com",
        "skills": ["inventory", "hindi"],
        "profile_url": "https://example.com/rohit-yadav",
    },
    {
        "full_name": "Divya Krishnan",
        "headline": "Store Manager",
        "location": "Bengaluru",
        "phone": "",
        "email": "divya.krishnan.demo@example.com",
        "skills": ["pos", "excel", "kannada", "english", "inventory"],
        "profile_url": "https://example.com/divya-krishnan",
    },
    {
        "full_name": "Imran Shaikh",
        "headline": "Delivery Executive",
        "location": "Mumbai",
        "phone": "",
        "email": "imran.shaikh.demo@example.com",
        "skills": ["driving", "hindi", "marathi"],
        "profile_url": "https://example.com/imran-shaikh",
    },
    {
        "full_name": "Kavita Menon",
        "headline": "HR Operations Executive",
        "location": "Kochi",
        "phone": "",
        "email": "kavita.menon.demo@example.com",
        "skills": ["excel", "english", "whatsapp"],
        "profile_url": "https://example.com/kavita-menon",
    },
    {
        "full_name": "Harpreet Kaur",
        "headline": "Customer Support Associate",
        "location": "Chandigarh",
        "phone": "",
        "email": "harpreet.kaur.demo@example.com",
        "skills": ["english", "hindi", "punjabi"],
        "profile_url": "https://example.com/harpreet-kaur",
    },
    {
        "full_name": "Ganesh Pillai",
        "headline": "Operations Executive",
        "location": "Coimbatore",
        "phone": "",
        "email": "ganesh.pillai.demo@example.com",
        "skills": ["excel", "inventory", "tamil"],
        "profile_url": "https://example.com/ganesh-pillai",
    },
    {
        "full_name": "Ayesha Siddiqui",
        "headline": "Nurse",
        "location": "Hyderabad",
        "phone": "",
        "email": "ayesha.siddiqui.demo@example.com",
        "skills": ["first aid", "english", "hindi", "urdu"],
        "profile_url": "https://example.com/ayesha-siddiqui",
    },
    {
        "full_name": "Nikhil Gupta",
        "headline": "Software Engineer",
        "location": "Noida",
        "phone": "",
        "email": "nikhil.gupta.demo@example.com",
        "skills": ["python", "sql", "english"],
        "profile_url": "https://example.com/nikhil-gupta",
    },
    {
        "full_name": "Sunita Pawar",
        "headline": "Picker Packer",
        "location": "Pune",
        "phone": "",
        "email": "sunita.pawar.demo@example.com",
        "skills": ["inventory", "marathi", "hindi"],
        "profile_url": "https://example.com/sunita-pawar",
    },
]


def _word_match(blob: str, term: str) -> bool:
    if not term:
        return False
    return bool(re.search(r"\b" + re.escape(term.lower()) + r"\b", blob))


def score_person_detailed(person: dict[str, Any], parsed_jd: dict[str, Any]) -> tuple[float, list[str]]:
    score = 10.0
    reasons: list[str] = []
    headline = (person.get("headline") or "").lower()
    location = (person.get("location") or "").lower()
    skills_list = [s.lower() for s in (person.get("skills") or [])]
    blob = " ".join([headline, location, " ".join(skills_list)])

    title = (parsed_jd.get("title_guess") or "").strip().lower()
    if title and (title in headline or all(_word_match(headline, tok) for tok in title.split() if len(tok) > 2)):
        score += 40
        reasons.append(f"Role match: {parsed_jd.get('title_guess')}")
    elif any(_word_match(headline, mh) for mh in (parsed_jd.get("must_haves") or [])):
        score += 28
        reasons.append("Related role title")

    loc = (parsed_jd.get("location_guess") or "").strip().lower()
    if loc and loc in location:
        score += 20
        reasons.append(f"Location: {person.get('location')}")

    matched_skills = [skill for skill in (parsed_jd.get("skills") or []) if _word_match(blob, skill)]
    if matched_skills:
        score += min(len(matched_skills) * 8, 24)
        reasons.append(f"Skills: {', '.join(matched_skills[:4])}")

    matched_langs = [lang for lang in (parsed_jd.get("languages") or []) if _word_match(blob, lang)]
    if matched_langs:
        score += min(len(matched_langs) * 4, 8)
        reasons.append(f"Languages: {', '.join(l.title() for l in matched_langs[:3])}")

    keyword_hits = 0
    for keyword in (parsed_jd.get("keywords") or [])[:12]:
        if keyword not in matched_skills and keyword not in matched_langs and _word_match(blob, keyword):
            keyword_hits += 1
    if keyword_hits:
        score += min(keyword_hits * 1.5, 6)

    return round(min(score, 99.0), 1), reasons


def score_person(person: dict[str, Any], parsed_jd: dict[str, Any]) -> float:
    score, _ = score_person_detailed(person, parsed_jd)
    return score
