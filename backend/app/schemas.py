from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

CANDIDATE_STATUSES = (
    "new",
    "sourced",
    "calling",
    "on_call",
    "contacted",
    "engaged",
    "shortlisted",
    "hired",
    "no_answer",
    "not_interested",
    "rejected",
    "opted_out",
)
AGENT_KINDS = ("screening", "outreach", "attendance", "custom")
OUTREACH_CHANNELS = ("voice", "whatsapp", "email")
ATTENDANCE_STATUSES = ("present", "late", "absent", "leave", "needs_review")
ATTENDANCE_METHODS = ("ivr", "landline_ivr", "voice", "rfid", "supervisor_sms", "ussd", "manual")


class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    company: str = Field(default="Hunar Demo Co", max_length=200)
    location: str = Field(default="", max_length=200)
    description: str = Field(min_length=1)
    employment_type: str = Field(default="full_time", max_length=64)


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, min_length=1)
    employment_type: str | None = Field(default=None, max_length=64)


class CandidateCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    phone: str = Field(default="", max_length=32)
    email: str = Field(default="", max_length=200)
    headline: str = Field(default="", max_length=300)
    location: str = Field(default="", max_length=200)
    skills: list[str] = Field(default_factory=list)
    source: str = Field(default="manual", max_length=64)
    profile_url: str = Field(default="", max_length=500)
    job_id: int | None = None
    score: float = Field(default=0, ge=0, le=100)
    status: str = Field(default="new", max_length=64)
    notes: str = ""


class CandidateUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=200)
    headline: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=200)
    skills: list[str] | None = None
    job_id: int | None = None
    status: str | None = Field(default=None, max_length=64)
    score: float | None = Field(default=None, ge=0, le=100)
    notes: str | None = None


class CandidateBulkCreate(BaseModel):
    job_id: int | None = None
    candidates: list[CandidateCreate] = Field(min_length=1, max_length=200)


class AgentCreate(BaseModel):
    kind: Literal["screening", "outreach", "attendance", "custom"] = Field(
        description="screening | outreach | attendance | custom"
    )
    name: str | None = Field(default=None, max_length=128)
    language: str = "ENGLISH"
    voice_persona: str = "NEHA"
    objective: str | None = None
    introduction: str | None = None
    agent_prompt: str | None = None
    result_prompt: str | None = None
    result_schema: dict[str, Any] | None = None


class CallCreate(BaseModel):
    agent_id: int
    callee_name: str = Field(min_length=1, max_length=200)
    mobile_number: str = Field(min_length=3, max_length=32)
    candidate_id: int | None = None
    job_id: int | None = None
    campaign_id: int | None = None
    worker_id: int | None = None
    purpose: str = "screening"
    custom_data: dict[str, str] = Field(default_factory=dict)
    from_phone_number: str | None = None
    timezone: str = "Asia/Kolkata"


class SearchRequest(BaseModel):
    job_id: int | None = None
    description: str = ""
    title: str = ""
    location: str = ""
    provider: Literal["auto", "pdl", "apollo", "demo"] = "auto"
    limit: int = Field(default=20, ge=1, le=100)
    save_to_job: bool = False


class OutreachLaunch(BaseModel):
    job_id: int
    candidate_ids: list[int] = Field(min_length=1, max_length=200)
    agent_id: int | None = None
    channels: list[Literal["voice", "whatsapp", "email"]] = Field(default_factory=lambda: ["voice", "whatsapp"])
    from_phone_number: str | None = None


class AttendanceMark(BaseModel):
    worker_id: int | None = None
    employee_code: str | None = None
    spoken_pin: str | None = None
    method: Literal["ivr", "landline_ivr", "voice", "rfid", "supervisor_sms", "ussd", "manual"] = "landline_ivr"
    status: Literal["present", "late", "absent", "leave", "needs_review"] = "present"
    notes: str = ""
    hunar_call_id: str = ""


class AttendanceVoice(BaseModel):
    worker_id: int
    agent_id: int | None = None
    mobile_number: str | None = None
    from_phone_number: str | None = None


class WebhookPayload(BaseModel):
    model_config = {"extra": "allow"}

    id: str | None = None
    status: str | None = None
    result: dict[str, Any] | None = None
    recording_url: str | None = None
    callee_name: str | None = None
    mobile_number: str | None = None
    received_at: datetime | None = None
