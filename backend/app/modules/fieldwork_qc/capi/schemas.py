"""DTOs for the CAPI import endpoints."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    source_tool: Optional[str] = Field(default=None, max_length=64)
    mapping: Dict[str, Any]


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: Optional[str] = None          # null for built-ins
    key: str                          # builtin name, or "saved:<id>"
    name: str
    label: str
    source_tool: Optional[str] = None
    builtin: bool = False
    description: Optional[str] = None
    mapping: Dict[str, Any]
    created_at: Optional[datetime] = None


class CandidateOut(BaseModel):
    key: str
    kind: str                         # builtin | saved
    id: Optional[str] = None
    name: str
    label: str
    confidence: float
    level: str                        # high | medium | low


class ResolvedField(BaseModel):
    column: str
    date_column: Optional[str] = None
    unit: Optional[str] = None
    format: Optional[str] = None


class ImportProblem(BaseModel):
    row: int
    external_id: Optional[str] = None
    field: str
    severity: str
    message: str


class PreviewOut(BaseModel):
    filename: str
    headers: List[str]
    detected: CandidateOut            # what auto-detection chose
    candidates: List[CandidateOut]
    profile_used: str                 # key actually applied (detected, chosen, or "custom")
    mapping: Dict[str, Any]           # the mapping that produced this preview (editable)
    resolved: Dict[str, Optional[ResolvedField]]   # canonical field -> actual column
    sample_values: Dict[str, List[Any]]            # header -> first few non-empty values
    answer_columns: List[str]
    unmapped_columns: List[str]
    preview_rows: List[Dict[str, Any]]             # first ~10 in canonical form
    problems: List[ImportProblem]                  # capped (see problems_total)
    problems_total: int
    problem_counts: Dict[str, int]                 # by field
    skipped: List[Dict[str, Any]]                  # rows that cannot be imported (capped)
    counts: Dict[str, int]                         # rows, importable, skipped, with_problems
    warnings: List[str]
