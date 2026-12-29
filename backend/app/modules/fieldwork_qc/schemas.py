"""Pydantic schemas for the Fieldwork QC / Verifier module."""

from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, ConfigDict, Field


class FieldworkBatchIn(BaseModel):
    """Create a fieldwork QC batch."""
    project_id: str
    name: str
    source: str = "excel"            # surveytogo | dooblo | excel | api
    market_id: Optional[str] = None
    integration_id: Optional[str] = None
    rules: Optional[Dict[str, Any]] = None   # thresholds + eligibility rules


class FieldworkBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    org_id: str
    project_id: str
    market_id: Optional[str] = None
    integration_id: Optional[str] = None
    name: str
    source: str
    status: str
    rules: Optional[Dict[str, Any]] = None
    result_summary: Optional[Dict[str, Any]] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class InterviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    org_id: str
    project_id: str
    batch_id: str
    external_id: Optional[str] = None
    interviewer_id: Optional[str] = None
    respondent_ref: Optional[str] = None
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    duration_sec: Optional[int] = None
    gps_lat: Optional[float] = None
    gps_lng: Optional[float] = None
    media_id: Optional[str] = None
    answers: Optional[Dict[str, Any]] = None
    qc_status: str
    qc_score: Optional[float] = None
    created_at: datetime


class FieldworkImportOut(BaseModel):
    """Status of an import job kicked off via POST /batches/{id}/import."""
    import_job_id: str
    batch_id: str
    status: str                                  # pending | running | completed | failed
    result_summary: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class ImportFromIntegrationIn(BaseModel):
    """Request body for POST /batches/{batch_id}/import-from-integration."""
    integration_id: str


class QCFlagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    interview_id: str
    batch_id: str
    check: str
    severity: str                                # info | warn | critical
    detail: Optional[Dict[str, Any]] = None
    status: str                                  # open | confirmed | dismissed
    reviewer_id: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    # Filled by the service (not ORM columns):
    reviewer_name: Optional[str] = None
    reason: Optional[str] = None                 # reviewer's note / reason
    review_time_unknown: bool = False            # reviewed before the audit trail existed
    created_at: datetime


class QCReviewEventOut(BaseModel):
    """One immutable audit record (see audit/)."""
    model_config = ConfigDict(from_attributes=True)
    id: str
    batch_id: str
    interview_id: Optional[str] = None
    flag_id: Optional[str] = None
    actor_id: Optional[str] = None
    actor_name: Optional[str] = None
    action: str
    check: Optional[str] = None
    severity: Optional[str] = None
    interviewer_id: Optional[str] = None
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    note: Optional[str] = None
    qc_status_before: Optional[str] = None
    qc_status_after: Optional[str] = None
    qc_score_before: Optional[float] = None
    qc_score_after: Optional[float] = None
    meta: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None         # None = legacy review, time unknown
    time_unknown: bool = False


class InterviewDetailOut(InterviewOut):
    """Interview detail with its QC flags, exclusion state and review history."""
    flags: list[QCFlagOut] = []
    excluded: bool = False
    exclusion_reason: Optional[str] = None
    history: list[QCReviewEventOut] = []


class InterviewerScoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    batch_id: str
    interviewer_id: str
    n_interviews: int
    avg_duration_sec: Optional[float] = None
    flag_rate: Optional[float] = None
    anomaly_score: Optional[float] = None
    computed_at: Optional[datetime] = None


class FlagResolveIn(BaseModel):
    """Reviewer decision on a QC flag."""
    status: str                                  # confirmed | dismissed
    note: Optional[str] = None


class InterviewerSummary(BaseModel):
    interviewer_id: str
    n_interviews: int
    avg_duration_sec: Optional[float] = None
    flag_rate: Optional[float] = None
    anomaly_score: Optional[float] = None


class TrendPoint(BaseModel):
    time: str
    approved: int
    rejected: int


class FieldworkReportOut(BaseModel):
    """Read-only QC report (fraud separated from eligibility screen-outs)."""
    interviews_total: int
    approved: int
    fraud_rejected: int
    ineligible: int
    needs_review: int
    by_check: Dict[str, int]
    interviewers: list[InterviewerSummary]
    trend: list[TrendPoint]


class FlagReopenIn(BaseModel):
    note: Optional[str] = None


class NoteIn(BaseModel):
    note: str
    flag_id: Optional[str] = None


class InterviewExcludeIn(BaseModel):
    reason: str


class InterviewReinstateIn(BaseModel):
    reason: Optional[str] = None


class RulesUpdateIn(BaseModel):
    rules: Dict[str, Any]
    reason: Optional[str] = None


class CheckStatusOut(BaseModel):
    """Whether one check can judge this batch, and why not (see engine.check_status)."""
    check: str
    ran: bool
    evaluated: int                               # interviews the check could judge
    total: int
    needs_setup: bool                            # a rule is missing, not the data
    reason: Optional[str] = None


class SetupQuestionOut(BaseModel):
    key: str
    answered: int
    distinct: int
    samples: list[str]
    choices: list[str]                           # every value, when there are few enough
    scale_max: Optional[int] = None              # set when it looks like a rating question


class BatchSetupOut(BaseModel):
    """Everything the QC setup screen needs to configure one batch."""
    batch_id: str
    interviews: int
    questions: list[SetupQuestionOut]
    suggested_rating_block: list[str]
    suggested_duplicate_block: list[str]
    median_duration_sec: Optional[int] = None
    gps_range: Optional[Dict[str, float]] = None
    rules: Dict[str, Any]                        # rules in effect; None = not set
    checks: list[CheckStatusOut]
    reviewed_flags: int                          # reopened if QC runs again
