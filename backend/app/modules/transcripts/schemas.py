"""Transcripts — DTOs (ViewModel layer)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from ...schemas import SegmentOut, TranscriptOut

Role = Literal["researcher", "participant"]


class SpeakerOut(BaseModel):
    speaker: str
    role: Role
    role_source: Literal["set", "guessed"]
    label: Optional[str] = None
    turns: int
    talk_time_sec: float


class MediaInfoOut(BaseModel):
    kind: Optional[str] = None            # audio | video
    filename: Optional[str] = None
    content_type: Optional[str] = None
    duration_sec: Optional[float] = None


class TranscriptDetailOut(TranscriptOut):
    content: str
    source_filename: Optional[str] = None
    segments: list[SegmentOut] = []
    speakers: list[SpeakerOut] = []
    media: Optional[MediaInfoOut] = None


class SpeakerRoleIn(BaseModel):
    role: Role
    label: Optional[str] = Field(None, max_length=80)


class SpeakerRolesIn(BaseModel):
    """speaker name (as it appears in segments) -> role + optional display label."""
    roles: dict[str, SpeakerRoleIn]


# --- PII masking ---------------------------------------------------------------------------

class PiiFindingOut(BaseModel):
    segment_idx: Optional[int] = None     # None when the transcript has no segments (free text)
    type: str
    start: int                            # offsets into the original segment text
    end: int
    original: str
    placeholder: str


class PiiSummaryOut(BaseModel):
    total: int
    by_type: dict[str, int]


class PiiReportOut(BaseModel):
    transcript_id: str
    summary: PiiSummaryOut
    findings: list[PiiFindingOut]


class MaskedSegmentOut(BaseModel):
    idx: int
    speaker: Optional[str] = None         # masked label: "Moderator" / "Participant 1"
    start_sec: Optional[float] = None
    end_sec: Optional[float] = None
    text: Optional[str] = None


class MaskedTranscriptOut(BaseModel):
    transcript_id: str
    segments: list[MaskedSegmentOut]
    speaker_labels: dict[str, str]        # raw speaker -> masked label
    content: Optional[str] = None         # masked free text, only when there are no segments
    summary: PiiSummaryOut


class PiiTermsIn(BaseModel):
    terms: list[str] = Field(default_factory=list, max_length=200)


class PiiTermsOut(BaseModel):
    project_id: str
    terms: list[str]


# --- translation ---------------------------------------------------------------------------

class TranslationRequestIn(BaseModel):
    target: Literal["en", "id"]


class TranslatedSegmentOut(BaseModel):
    idx: int
    text: str


class TranslationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    transcript_id: str
    language: str
    status: Literal["pending", "running", "done", "error"]
    masked: bool = False                  # PII was masked before translating (UU PDP)
    mode: Optional[str] = None            # gemini | claude
    model: Optional[str] = None
    error: Optional[str] = None
    progress_done: int = 0
    progress_total: int = 0
    updated_at: Optional[datetime] = None


class TranslationDetailOut(TranslationOut):
    segments: list[TranslatedSegmentOut] = []
