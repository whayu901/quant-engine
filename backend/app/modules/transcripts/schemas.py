"""Transcripts — DTOs (ViewModel layer)."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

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
