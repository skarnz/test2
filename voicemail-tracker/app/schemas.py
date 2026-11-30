from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel


class VoicemailWebhook(BaseModel):
    type: str = "voicemail"
    timestamp: str
    caller_number: str
    transcription: str
    duration_seconds: Optional[float] = None
    audio_filename: Optional[str] = None


class VoicemailResponse(BaseModel):
    id: int
    caller_number: str
    received_at: datetime
    transcription: str
    duration_seconds: Optional[float]
    audio_filename: Optional[str]
    category: Optional[str]
    category_reason: Optional[str]
    delegatable: Optional[bool]
    status: str
    resolved_at: Optional[datetime]
    cycle_time_mins: Optional[float]
    created_at: datetime

    class Config:
        from_attributes = True


class WeeklySummary(BaseModel):
    week_start: date
    week_end: date
    total_voicemails: int
    category_breakdown: dict[str, int]
    delegation_pct: float
    avg_cycle_time_mins: Optional[float]
    resolved_count: int
    pending_count: int
