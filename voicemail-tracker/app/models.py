import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Float, Boolean, DateTime
from app.database import Base


class CategoryEnum(str, enum.Enum):
    routine_question = "routine_question"
    appointment_request = "appointment_request"
    complaint = "complaint"
    requires_judgment = "requires_judgment"
    unclassified = "unclassified"


class Voicemail(Base):
    __tablename__ = "voicemails"

    id = Column(Integer, primary_key=True, autoincrement=True)
    caller_number = Column(String, nullable=False)
    received_at = Column(DateTime, nullable=False)
    transcription = Column(Text, nullable=False)
    duration_seconds = Column(Float)
    audio_filename = Column(String)

    category = Column(String)
    category_reason = Column(Text)
    delegatable = Column(Boolean)

    status = Column(String, default="pending")
    resolved_at = Column(DateTime, nullable=True)
    cycle_time_mins = Column(Float, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
