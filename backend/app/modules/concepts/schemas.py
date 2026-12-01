"""Concepts — DTOs (ViewModel layer)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from ..analysis.schemas import CitationOut, ParticipantOut, ProgressOut

StudyStatus = Literal["pending", "running", "done", "error"]
Sentiment = Literal["positive", "mixed", "negative", "neutral"]

MAX_CONCEPTS = 8
MAX_DIMENSIONS = 8


class ConceptIn(BaseModel):
    label: str = Field(..., min_length=1, max_length=80)
    description: str = Field("", max_length=1000)
    aliases: list[str] = []

    @field_validator("label", "description")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("aliases")
    @classmethod
    def _aliases(cls, v: list[str]) -> list[str]:
        out = list(dict.fromkeys(a.strip() for a in v if a and a.strip()))
        if len(out) > 15 or any(len(a) > 60 for a in out):
            raise ValueError("At most 15 aliases of up to 60 characters per concept")
        return out


def _clean_concepts(v: list[ConceptIn]) -> list[ConceptIn]:
    if not v:
        raise ValueError("Add at least one concept")
    if len(v) > MAX_CONCEPTS:
        raise ValueError(f"At most {MAX_CONCEPTS} concepts per test")
    labels = [c.label.lower() for c in v]
    if len(set(labels)) != len(labels):
        raise ValueError("Concept names must be different")
    return v


def _clean_dimensions(v: Optional[list[str]]) -> Optional[list[str]]:
    if v is None:
        return None
    out = list(dict.fromkeys(d.strip() for d in v if d and d.strip()))
    if len(out) > MAX_DIMENSIONS or any(len(d) > 60 for d in out):
        raise ValueError(f"At most {MAX_DIMENSIONS} dimensions of up to 60 characters")
    return out


class StudyCreateIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    concepts: list[ConceptIn]
    dimensions: Optional[list[str]] = None        # None = defaults; [] = no ratings
    transcript_ids: Optional[list[str]] = None    # None = every ready interview in the project

    _c = field_validator("concepts")(_clean_concepts)
    _d = field_validator("dimensions")(_clean_dimensions)


class StudyUpdateIn(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    concepts: Optional[list[ConceptIn]] = None
    dimensions: Optional[list[str]] = None
    transcript_ids: Optional[list[str]] = None

    @field_validator("concepts")
    @classmethod
    def _c(cls, v):
        return None if v is None else _clean_concepts(v)

    _d = field_validator("dimensions")(_clean_dimensions)


class ConceptOut(BaseModel):
    id: str
    label: str
    description: str = ""
    aliases: list[str] = []


class DimensionOut(BaseModel):
    id: str
    label: str


class InterviewOut(BaseModel):
    id: str
    title: str


class StudySummaryOut(BaseModel):
    id: str
    project_id: str
    name: str
    status: StudyStatus
    error: Optional[str] = None
    mode: Optional[str] = None           # claude | gemini | extractive
    model: Optional[str] = None
    progress: ProgressOut = ProgressOut()
    concept_count: int
    interview_count: int
    created_at: datetime
    run_at: Optional[str] = None


class StudyDetailOut(StudySummaryOut):
    concepts: list[ConceptOut]
    dimensions: list[DimensionOut]
    interviews: list[InterviewOut]
    transcript_ids: list[str]


class ClaimOut(BaseModel):
    text: str
    citations: list[CitationOut] = []


class ThemeOut(ClaimOut):
    count: int = 0


class CellOut(BaseModel):
    participant_id: str
    concept_id: str
    discussed: bool
    summary: str = ""
    sentiment: Optional[Sentiment] = None
    ratings: dict[str, int] = {}
    likes: list[ClaimOut] = []
    dislikes: list[ClaimOut] = []
    citations: list[CitationOut] = []     # all evidence for the cell (summary + likes + dislikes)


class RatingOut(BaseModel):
    dimension_id: str
    label: str
    avg: Optional[float] = None
    n: int = 0


class ScorecardOut(BaseModel):
    concept_id: str
    label: str
    summary: str = ""
    discussed: int = 0
    total: int = 0
    sentiment_counts: dict[str, int] = {}
    sentiment_n: int = 0                          # participants with a sentiment (0 in extractive mode)
    sentiment_pct: dict[str, Optional[float]] = {}
    ratings: list[RatingOut] = []
    top_likes: list[ThemeOut] = []
    top_dislikes: list[ThemeOut] = []


class PreferenceOut(BaseModel):
    participant_id: str
    concept_id: str
    concept_label: str
    reason: str = ""
    citations: list[CitationOut] = []


class OverallOut(BaseModel):
    preferred_concept_id: Optional[str] = None
    preferred_label: Optional[str] = None
    summary: str = ""
    reasons: list[ClaimOut] = []
    preferences: list[PreferenceOut] = []         # who preferred what


class ResultsOut(StudyDetailOut):
    participants: list[ParticipantOut] = []
    scorecards: list[ScorecardOut] = []
    overall: OverallOut = OverallOut()
    cells: list[CellOut] = []
