"""DTOs for the audit report (JSON view used by the UI; docx/xlsx render the same data)."""

from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel


class AuditCover(BaseModel):
    batch_id: str
    batch_name: str
    project_id: str
    project_name: Optional[str] = None
    data_source: str
    batch_status: str
    fieldwork_start: Optional[datetime] = None
    fieldwork_end: Optional[datetime] = None
    generated_at: datetime
    generated_by: Optional[str] = None
    rules_version: str
    last_qc_run_at: Optional[datetime] = None


class CheckCoverage(BaseModel):
    check: str
    label: str
    severity: str
    flags: int
    open: int
    confirmed: int
    dismissed: int


class AuditCoverage(BaseModel):
    interviews_received: int
    interviews_checked: int
    pct_checked: float
    flags_total: int
    flags_open: int
    flags_confirmed: int
    flags_dismissed: int
    flags_reviewed: int
    pct_flags_reviewed: float
    flags_by_severity: Dict[str, int]
    by_check: list[CheckCoverage]
    flagged_interviews: int
    flagged_interviews_fully_reviewed: int
    pct_flagged_interviews_reviewed: float
    legacy_reviews_time_unknown: int
    checks_not_run: list[str] = []     # labels; "no flags" says nothing about these
    validation_complete: bool
    validation_statement: str


class ExcludedInterview(BaseModel):
    interview_id: str
    external_id: Optional[str] = None
    interviewer_id: Optional[str] = None
    reason: Optional[str] = None
    excluded_by: Optional[str] = None
    excluded_at: Optional[datetime] = None


class AuditOutcomes(BaseModel):
    passed: int
    flag: int
    review: int
    reject: int
    pending: int
    # Fraud and eligibility are separate axes (a record may be on both).
    fraud_suspected: int          # active (non-dismissed) fabrication flag
    fraud_confirmed: int          # reviewer-confirmed fabrication flag
    ineligible_suspected: int
    ineligible_confirmed: int
    excluded_count: int
    excluded: list[ExcludedInterview]


class AuditInterviewer(BaseModel):
    interviewer_id: str
    interviews: int
    flagged_interviews: int
    flag_rate: float
    anomaly_score: float
    open_flags: int
    confirmed_fraud_interviews: int
    recommendation: str
    recommendation_level: str     # none | monitor | back_check | remove
    recommendation_note: str = "Recommendation for the fieldwork manager, not a decision."


class AuditMethodCheck(BaseModel):
    check: str
    label: str
    severity: str
    description: str
    threshold: str
    ran: bool
    run_note: str                 # "48 of 52 interviews", or "Not run: <reason>"


class AuditMethod(BaseModel):
    checks: list[AuditMethodCheck]
    statements: list[str]
    rules: Dict[str, Any]


class AuditLogSummary(BaseModel):
    events_total: int
    by_action: Dict[str, int]
    first_event_at: Optional[datetime] = None
    last_event_at: Optional[datetime] = None


class AuditReportOut(BaseModel):
    cover: AuditCover
    coverage: AuditCoverage
    outcomes: AuditOutcomes
    interviewers: list[AuditInterviewer]
    method: AuditMethod
    log: AuditLogSummary
