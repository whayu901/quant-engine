"""Transcripts — Model layer: privacy + translation tables (Transcript itself lives in app/models.py)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint

from ...database import Base
from ...models import _uid


class ProjectPiiTerms(Base):
    """Per-project custom terms to mask (client names, internal code names, ...)."""
    __tablename__ = "project_pii_terms"
    project_id = Column(String(32), ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    org_id = Column(String(32), ForeignKey("orgs.id"), nullable=False, index=True)
    terms = Column(JSON, nullable=False, default=list)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TranscriptTranslation(Base):
    """One translation per transcript + language; a new request overwrites it."""
    __tablename__ = "transcript_translations"
    __table_args__ = (UniqueConstraint("transcript_id", "language", name="uq_transcript_translation_lang"),)
    id = Column(String(32), primary_key=True, default=_uid)
    org_id = Column(String(32), ForeignKey("orgs.id"), nullable=False, index=True)
    transcript_id = Column(String(32), ForeignKey("transcripts.id", ondelete="CASCADE"),
                           nullable=False, index=True)
    language = Column(String(8), nullable=False)               # "en" | "id" (the target)
    status = Column(String(16), nullable=False, default="pending")   # pending|running|done|error
    segments = Column(JSON, default=list)                      # [{"idx": int, "text": str}]
    masked = Column(Boolean, nullable=False, default=False)    # PII was masked before translating
    mode = Column(String(16))                                  # gemini | claude
    model = Column(String(64))
    error = Column(Text, default="")
    progress_done = Column(Integer, default=0)
    progress_total = Column(Integer, default=0)
    tokens = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
