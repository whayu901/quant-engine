"""Append-only audit-event recording. Pure helpers: callers own the transaction."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..models import QCReviewEvent

# Actions that count as a human review decision on a flag.
REVIEW_ACTIONS = ("confirmed", "dismissed")
ALL_ACTIONS = ("confirmed", "dismissed", "reopened", "note", "interview_excluded",
               "interview_reinstated", "rules_changed", "qc_run")


def actor_label(user) -> Optional[str]:
    if user is None:
        return None
    return getattr(user, "name", None) or getattr(user, "email", None)


def rules_hash(rules: Optional[dict]) -> str:
    blob = json.dumps(rules or {}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:8]


def snapshot(interview) -> tuple[Optional[str], Optional[float]]:
    return (interview.qc_status, interview.qc_score) if interview is not None else (None, None)


def record_event(db: Session, *, org_id: str, batch_id: str, action: str, user=None,
                 interview=None, flag=None, from_status: Optional[str] = None,
                 to_status: Optional[str] = None, note: Optional[str] = None,
                 before: Optional[tuple] = None, meta: Optional[dict[str, Any]] = None
                 ) -> QCReviewEvent:
    """Add one event to the session (not committed). `before` is the interview's
    (qc_status, qc_score) prior to the action; the 'after' is read from the
    interview now, so call this after re-scoring."""
    after = snapshot(interview)
    before = before or (None, None)
    ev = QCReviewEvent(
        org_id=org_id, batch_id=batch_id,
        interview_id=interview.id if interview is not None else (flag.interview_id if flag else None),
        flag_id=flag.id if flag is not None else None,
        actor_id=getattr(user, "id", None), actor_name=actor_label(user),
        action=action,
        check=flag.check if flag is not None else None,
        severity=flag.severity if flag is not None else None,
        interviewer_id=interview.interviewer_id if interview is not None else None,
        from_status=from_status, to_status=to_status,
        note=(note or None),
        qc_status_before=before[0], qc_status_after=after[0],
        qc_score_before=before[1], qc_score_after=after[1],
        meta=meta,
    )
    db.add(ev)
    return ev


def legacy_review_events(flags, interviews_by_id: dict, names: dict) -> list[dict]:
    """Represent flags reviewed before the audit trail existed.

    A non-open flag with no recorded event gets one synthetic entry with
    created_at=None and time_unknown=True — we never invent a timestamp.
    """
    out = []
    for f in flags:
        if f.status == "open":
            continue
        iv = interviews_by_id.get(f.interview_id)
        out.append({
            "id": f"legacy-{f.id}", "batch_id": f.batch_id, "interview_id": f.interview_id,
            "flag_id": f.id, "actor_id": f.reviewer_id,
            "actor_name": names.get(f.reviewer_id) if f.reviewer_id else None,
            "action": f.status, "check": f.check, "severity": f.severity,
            "interviewer_id": iv.interviewer_id if iv else None,
            "from_status": "open", "to_status": f.status,
            "note": (f.detail or {}).get("reviewer_note"),
            "qc_status_before": None, "qc_status_after": None,
            "qc_score_before": None, "qc_score_after": None, "meta": None,
            "created_at": f.reviewed_at, "time_unknown": f.reviewed_at is None,
        })
    return out


def record_run_event(db: Session, batch, *, rules: dict, by_check: dict, by_status: dict,
                     n_interviews: int, prior_reviewed_flags: int = 0,
                     actor_id: Optional[str] = None) -> QCReviewEvent:
    """Batch-level event for a QC run: rules snapshot + detector counts.

    A re-run recreates every flag, so the number of previously reviewed flags
    that were discarded is recorded too (their own events remain in the log).
    """
    from .... import models as core_models  # local: avoid import cycle at app start
    actor = db.get(core_models.User, actor_id) if actor_id else None
    note = None
    if prior_reviewed_flags:
        note = (f"Re-run: {prior_reviewed_flags} previously reviewed flags were regenerated "
                f"as open and need to be reviewed again.")
    ev = record_event(db, org_id=batch.org_id, batch_id=batch.id, action="qc_run", user=actor,
                      note=note,
                      meta={"rules": rules, "rules_hash": rules_hash(rules), "interviews": n_interviews,
                            "flags_by_check": by_check, "by_status": by_status,
                            "flags_total": sum(by_check.values()),
                            "prior_reviewed_flags_discarded": prior_reviewed_flags})
    return ev
