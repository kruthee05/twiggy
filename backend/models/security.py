import datetime
from sqlalchemy import Column, String, ForeignKey, DateTime, JSON
from backend.database import Base

class SecurityEvent(Base):
    __tablename__ = "security_events"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=True, index=True)
    event_type = Column(String, nullable=False, index=True) # PROMPT_INJECTION, DIET_VIOLATION, ALLERGEN_VIOLATION, BUDGET_VIOLATION, CONFIRMATION_FAILURE
    description = Column(String, nullable=False)
    details = Column(JSON, nullable=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
