import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text

from db import Base


class ScanReport(Base):
    __tablename__ = "scan_reports"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    input_type = Column(String(20), nullable=False)  # paste | upload | github
    source_url = Column(Text, nullable=True)
    language = Column(String(32), nullable=False)

    score = Column(Integer, nullable=False)
    grade = Column(String(4), nullable=False)
    label = Column(String(64), nullable=False)
    color = Column(String(16), nullable=False)

    findings_json = Column(Text, nullable=False)  # JSON string
    scanner_errors_json = Column(Text, nullable=False)  # JSON string


class ApiKey(Base):
    __tablename__ = "api_keys"

    key = Column(String(64), primary_key=True)
    name = Column(String(64), nullable=False)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    # simple counter-based rate limit window can be implemented later
