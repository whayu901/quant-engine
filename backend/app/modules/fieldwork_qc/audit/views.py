"""Shared read helpers that turn ORM rows into DTOs for the review flow."""

from __future__ import annotations

from typing import Optional

from .. import engine
from ..schemas import QCFlagOut, QCReviewEventOut
from .recorder import legacy_review_events

REVIEW_STATE_ACTIONS = ("confirmed", "dismissed", "reopened")


def flag_out(repo, flag, names: Optional[dict] = None) -> QCFlagOut:
    out = QCFlagOut.model_validate(flag)
    names = names if names is not None else repo.user_names([flag.reviewer_id])
    out.reviewer_name = names.get(flag.reviewer_id) if flag.reviewer_id else None
    out.reason = (flag.detail or {}).get("reviewer_note")
    out.review_time_unknown = flag.status != "open" and flag.reviewed_at is None
    return out


def rescore(repo, interview) -> None:
    """Re-score an interview from its non-dismissed flags (dismiss all -> pass)."""
    active = [f for f in repo.flags_for_interview(interview.id) if f.status != "dismissed"]
    interview.qc_status, interview.qc_score = engine.score(
        [{"check": f.check, "severity": f.severity} for f in active])


def exclusion_state(events) -> tuple[bool, Optional[str]]:
    """(excluded?, reason) from the latest exclude/reinstate event."""
    last = None
    for e in events:  # ascending
        if e.action in ("interview_excluded", "interview_reinstated"):
            last = e
    if last is not None and last.action == "interview_excluded":
        return True, last.note
    return False, None


def history(repo, interview, flags=None) -> tuple[list[QCReviewEventOut], bool, Optional[str]]:
    """Timeline for one interview: legacy (time-unknown) reviews first, then events."""
    events = repo.events_for_interview(interview.id)
    flags = flags if flags is not None else repo.flags_for_interview(interview.id)
    decided = {e.flag_id for e in events if e.action in REVIEW_STATE_ACTIONS and e.flag_id}
    names = repo.user_names([f.reviewer_id for f in flags])
    legacy = legacy_review_events([f for f in flags if f.id not in decided],
                                  {interview.id: interview}, names)
    items = [QCReviewEventOut.model_validate(r) for r in legacy]
    items += [QCReviewEventOut.model_validate(e) for e in events]
    excluded, reason = exclusion_state(events)
    return items, excluded, reason
