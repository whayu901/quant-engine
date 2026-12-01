"""Fieldwork QC — Model layer: every database query for this module.

Rules: queries only. No HTTP, no business decisions, no commits except via
`save()` / `commit()` so the service decides the transaction boundary.
All reads are tenant-scoped by `org_id`.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ... import models as core_models
from ...models_phase1 import ImportJob, Integration
from .models import FieldworkBatch, Interview, QCFlag, InterviewerScore, QCReviewEvent


class FieldworkRepository:
    def __init__(self, db: Session, org_id: str):
        self.db = db
        self.org_id = org_id

    # --- generic tenant-scoped fetch -------------------------------------

    def _owned(self, model, obj_id: str):
        obj = self.db.get(model, obj_id)
        if not obj or getattr(obj, "org_id", None) != self.org_id:
            return None
        return obj

    def get_project(self, project_id: str) -> Optional[core_models.Project]:
        return self._owned(core_models.Project, project_id)

    def get_batch(self, batch_id: str) -> Optional[FieldworkBatch]:
        return self._owned(FieldworkBatch, batch_id)

    def get_interview(self, interview_id: str) -> Optional[Interview]:
        return self._owned(Interview, interview_id)

    def get_flag(self, flag_id: str) -> Optional[QCFlag]:
        return self._owned(QCFlag, flag_id)

    def get_integration(self, integration_id: str) -> Optional[Integration]:
        return self._owned(Integration, integration_id)

    def get_import_job(self, job_id: str) -> Optional[ImportJob]:
        # By PK on purpose: a failed task may have expunged the original instance.
        return self.db.get(ImportJob, job_id)

    # --- batches ------------------------------------------------------------

    def list_batches(self, project_id: Optional[str], skip: int, limit: int):
        q = self.db.query(FieldworkBatch).filter(FieldworkBatch.org_id == self.org_id)
        if project_id:
            q = q.filter(FieldworkBatch.project_id == project_id)
        total = q.with_entities(func.count(FieldworkBatch.id)).scalar()
        items = q.order_by(FieldworkBatch.created_at.desc()).offset(skip).limit(limit).all()
        return items, total

    # --- interviews -----------------------------------------------------------

    def list_interviews(self, batch_id: str, status: Optional[str], skip: int, limit: int):
        q = self.db.query(Interview).filter(
            Interview.org_id == self.org_id, Interview.batch_id == batch_id)
        if status:
            q = q.filter(Interview.qc_status == status)
        total = q.with_entities(func.count(Interview.id)).scalar()
        items = (q.order_by(Interview.created_at.asc(), Interview.external_id.asc())
                 .offset(skip).limit(limit).all())
        return items, total

    def all_interviews(self, batch_id: str) -> list[Interview]:
        return (self.db.query(Interview)
                .filter(Interview.org_id == self.org_id, Interview.batch_id == batch_id)
                .all())

    # --- flags ------------------------------------------------------------------

    def flags_for_interview(self, interview_id: str) -> list[QCFlag]:
        return (self.db.query(QCFlag)
                .filter(QCFlag.interview_id == interview_id)
                .order_by(QCFlag.severity.desc(), QCFlag.check.asc())
                .all())

    def active_checks_by_interview(self, batch_id: str) -> dict[str, set[str]]:
        """interview.id -> set of non-dismissed check names for a batch."""
        rows = (self.db.query(QCFlag.interview_id, QCFlag.check)
                .filter(QCFlag.batch_id == batch_id, QCFlag.status != "dismissed")
                .all())
        out: dict[str, set[str]] = {}
        for interview_id, check in rows:
            out.setdefault(interview_id, set()).add(check)
        return out

    # --- interviewer scores -------------------------------------------------------

    def interviewer_scores(self, batch_id: str) -> list[InterviewerScore]:
        return (self.db.query(InterviewerScore)
                .filter(InterviewerScore.org_id == self.org_id,
                        InterviewerScore.batch_id == batch_id)
                .order_by(InterviewerScore.anomaly_score.desc(),
                          InterviewerScore.interviewer_id.asc())
                .all())

    # --- audit trail ------------------------------------------------------------

    def flags_for_batch(self, batch_id: str) -> list[QCFlag]:
        return (self.db.query(QCFlag)
                .filter(QCFlag.org_id == self.org_id, QCFlag.batch_id == batch_id)
                .order_by(QCFlag.created_at.asc(), QCFlag.id.asc()).all())

    def _events_q(self, batch_id: str):
        return self.db.query(QCReviewEvent).filter(
            QCReviewEvent.org_id == self.org_id, QCReviewEvent.batch_id == batch_id)

    def all_events(self, batch_id: str) -> list[QCReviewEvent]:
        return (self._events_q(batch_id)
                .order_by(QCReviewEvent.created_at.asc(), QCReviewEvent.id.asc()).all())

    def list_events(self, batch_id: str, *, interviewer_id=None, check=None, action=None,
                    actor_id=None, interview_id=None, skip: int = 0, limit: int = 50):
        q = self._events_q(batch_id)
        if interviewer_id:
            q = q.filter(QCReviewEvent.interviewer_id == interviewer_id)
        if check:
            q = q.filter(QCReviewEvent.check == check)
        if action:
            q = q.filter(QCReviewEvent.action == action)
        if actor_id:
            q = q.filter(QCReviewEvent.actor_id == actor_id)
        if interview_id:
            q = q.filter(QCReviewEvent.interview_id == interview_id)
        total = q.with_entities(func.count(QCReviewEvent.id)).scalar()
        items = (q.order_by(QCReviewEvent.created_at.desc(), QCReviewEvent.id.desc())
                 .offset(skip).limit(limit).all())
        return items, total

    def events_for_interview(self, interview_id: str) -> list[QCReviewEvent]:
        return (self.db.query(QCReviewEvent)
                .filter(QCReviewEvent.org_id == self.org_id,
                        QCReviewEvent.interview_id == interview_id)
                .order_by(QCReviewEvent.created_at.asc(), QCReviewEvent.id.asc()).all())

    def user_names(self, user_ids) -> dict[str, str]:
        ids = [i for i in set(user_ids) if i]
        if not ids:
            return {}
        rows = (self.db.query(core_models.User.id, core_models.User.name, core_models.User.email)
                .filter(core_models.User.id.in_(ids), core_models.User.org_id == self.org_id).all())
        return {uid: (name or email) for uid, name, email in rows}

    # --- unit of work ---------------------------------------------------------------

    def add(self, obj) -> None:
        self.db.add(obj)

    def commit(self) -> None:
        self.db.commit()

    def refresh(self, obj) -> None:
        self.db.refresh(obj)
