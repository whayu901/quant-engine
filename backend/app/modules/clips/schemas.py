"""Clips — ViewModel DTOs."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class ClipCreateIn(BaseModel):
    """Either a turn range (start_idx..end_idx, inclusive) or explicit seconds."""
    start_idx: Optional[int] = Field(None, ge=0)
    end_idx: Optional[int] = Field(None, ge=0)
    start_sec: Optional[float] = Field(None, ge=0)
    end_sec: Optional[float] = Field(None, ge=0)
    title: Optional[str] = Field(None, max_length=200)
    note: Optional[str] = Field(None, max_length=4000)
    tags: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _one_way_to_select(self):
        by_turn = self.start_idx is not None or self.end_idx is not None
        by_time = self.start_sec is not None or self.end_sec is not None
        if by_turn == by_time:
            raise ValueError("Give either start_idx/end_idx or start_sec/end_sec")
        if by_turn:
            if self.start_idx is None:
                raise ValueError("start_idx is required")
            if self.end_idx is None:
                self.end_idx = self.start_idx
        elif self.start_sec is None or self.end_sec is None:
            raise ValueError("start_sec and end_sec are both required")
        return self


class ClipUpdateIn(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    note: Optional[str] = Field(None, max_length=4000)
    tags: Optional[list[str]] = Field(None, max_length=20)


class ClipOut(BaseModel):
    id: str
    project_id: str
    transcript_id: str
    transcript_title: str
    title: str
    note: Optional[str] = None
    tags: list[str] = []
    quote_text: str
    speakers: list[str] = []          # raw speaker names
    speaker_labels: list[str] = []    # display labels (moderator/respondent names)
    start_idx: Optional[int] = None
    end_idx: Optional[int] = None
    start_sec: float = 0
    end_sec: float = 0
    duration_sec: float = 0
    has_media: bool                   # False = text-only quote clip
    media_kind: Optional[str] = None  # audio | video
    created_at: datetime


class ReelCreateIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    clip_ids: list[str] = Field(default_factory=list, max_length=100)


class ReelUpdateIn(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    clip_ids: Optional[list[str]] = Field(None, max_length=100)   # full ordered list (reorder/add/remove)


class ReelRenderIn(BaseModel):
    mask_pii: bool = False            # cards + captions use the transcript Masked-view placeholders


class ReelItemOut(BaseModel):
    position: int
    clip: ClipOut


class ReelSummaryOut(BaseModel):
    id: str
    project_id: str
    title: str
    status: str                       # draft | processing | ready | failed
    error: Optional[str] = None
    clip_count: int
    duration_sec: float               # sum of the clips (rendered file adds a short title card)
    download_ready: bool
    mask_pii: bool = False            # the last render choice (the audio itself is never masked)
    created_at: datetime
    updated_at: Optional[datetime] = None


class ReelDetailOut(ReelSummaryOut):
    items: list[ReelItemOut]
