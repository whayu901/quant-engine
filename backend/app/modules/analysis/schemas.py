"""Analysis — DTOs (ViewModel layer)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

GridStatus = Literal["pending", "running", "done", "error"]
CellStatus = Literal["answered", "not_discussed"]

MAX_QUESTIONS = 20


def _clean_questions(v: list[str]) -> list[str]:
    qs = [q.strip() for q in v if q and q.strip()]
    if not qs:
        raise ValueError("Add at least one research question")
    if len(qs) > MAX_QUESTIONS:
        raise ValueError(f"At most {MAX_QUESTIONS} questions per grid")
    if any(len(q) > 500 for q in qs):
        raise ValueError("A question can be at most 500 characters")
    return qs


class GridCreateIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    questions: list[str]
    transcript_ids: Optional[list[str]] = None   # default: every ready transcript in the project

    _q = field_validator("questions")(_clean_questions)


class GridUpdateIn(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    questions: Optional[list[str]] = None

    @field_validator("questions")
    @classmethod
    def _questions(cls, v):
        return None if v is None else _clean_questions(v)


class ProgressOut(BaseModel):
    done: int = 0
    total: int = 0


class GridSummaryOut(BaseModel):
    id: str
    project_id: str
    name: str
    status: GridStatus
    error: Optional[str] = None
    mode: Optional[str] = None           # claude | extractive
    model: Optional[str] = None
    progress: ProgressOut = ProgressOut()
    question_count: int
    interview_count: int
    created_at: datetime
    run_at: Optional[str] = None


class QuestionOut(BaseModel):
    id: str
    text: str


class CitationOut(BaseModel):
    transcript_id: str
    transcript_title: str
    segment_idx: int
    speaker: str
    speaker_label: str
    text: str
    start_sec: Optional[float] = None


class ParticipantOut(BaseModel):
    id: str
    transcript_id: str
    transcript_title: str
    speaker: str
    label: str


class CellOut(BaseModel):
    participant_id: str
    question_id: str
    status: CellStatus
    summary: str = ""
    citations: list[CitationOut] = []


class GridDetailOut(GridSummaryOut):
    questions: list[QuestionOut]
    participants: list[ParticipantOut]
    cells: list[CellOut]


class KeyPointOut(BaseModel):
    text: str
    citations: list[CitationOut] = []


class CoverageOut(BaseModel):
    discussed: int
    total: int


class QuestionReportOut(BaseModel):
    id: str
    text: str
    summary: str
    coverage: CoverageOut
    points: list[KeyPointOut]


class ReportOut(BaseModel):
    grid_id: str
    grid_name: str
    status: GridStatus
    mode: Optional[str] = None
    model: Optional[str] = None
    generated_at: Optional[datetime] = None
    interviews: int = 0
    participants: int = 0
    questions: list[QuestionReportOut] = []
