"""Audit ViewModel: event queries, report generation, and the non-decision
review actions (reopen, note, exclude/reinstate, rule changes). All of them
append an event; nothing here updates or deletes one."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from .... import models as core_models, schemas as core_schemas
from ....core.exceptions import (
    BusinessRuleViolationException, ResourceNotFoundException, ValidationException,
)
from .. import engine, qc_setup
from ..schemas import (
    FlagReopenIn, FieldworkBatchOut, InterviewDetailOut, InterviewExcludeIn,
    InterviewReinstateIn, NoteIn, QCFlagOut, QCReviewEventOut, RulesUpdateIn,
)
from . import recorder, views
from .render_docx import render_docx
from .render_xlsx import render_xlsx
from .report import build_audit
from .schemas import AuditReportOut


def _filename(batch, ext: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in (batch.name or "batch"))
    return f"fieldwork-validation-audit_{safe}_{datetime.utcnow():%Y%m%d}.{ext}"


class QCAuditService:
    def __init__(self, repo, user: core_models.User):
        self.repo = repo
        self.user = user

    def _batch(self, batch_id: str):
        b = self.repo.get_batch(batch_id)
        if not b:
            raise ResourceNotFoundException("FieldworkBatch", batch_id)
        return b

    def _interview(self, interview_id: str):
        iv = self.repo.get_interview(interview_id)
        if not iv:
            raise ResourceNotFoundException("Interview", interview_id)
        return iv

    # --- reads ---------------------------------------------------------------------

    def list_events(self, batch_id: str, *, interviewer_id, check, action, actor_id, interview_id,
                    skip: int, limit: int):
        self._batch(batch_id)
        items, total = self.repo.list_events(
            batch_id, interviewer_id=interviewer_id, check=check, action=action,
            actor_id=actor_id, interview_id=interview_id, skip=skip, limit=limit)
        return core_schemas.PaginatedResponse[QCReviewEventOut](
            items=[QCReviewEventOut.model_validate(e) for e in items],
            total=total, skip=skip, limit=limit, has_more=(skip + limit) < total)

    def interview_history(self, interview_id: str) -> list[QCReviewEventOut]:
        iv = self._interview(interview_id)
        return views.history(self.repo, iv)[0]

    def report(self, batch_id: str) -> AuditReportOut:
        return build_audit(self.repo, self._batch(batch_id), self.user).report

    def report_docx(self, batch_id: str) -> tuple[bytes, str]:
        batch = self._batch(batch_id)
        return render_docx(build_audit(self.repo, batch, self.user)), _filename(batch, "docx")

    def report_xlsx(self, batch_id: str) -> tuple[bytes, str]:
        batch = self._batch(batch_id)
        return render_xlsx(build_audit(self.repo, batch, self.user)), _filename(batch, "xlsx")

    # --- review actions ----------------------------------------------------------------

    def reopen_flag(self, flag_id: str, body: FlagReopenIn) -> QCFlagOut:
        flag = self.repo.get_flag(flag_id)
        if not flag:
            raise ResourceNotFoundException("QCFlag", flag_id)
        if flag.status == "open":
            raise BusinessRuleViolationException("flag_already_open", "This flag is already open.")
        interview = self.repo.get_interview(flag.interview_id)
        before = recorder.snapshot(interview)
        from_status = flag.status
        flag.status = "open"
        flag.reviewer_id = None
        flag.reviewed_at = None
        detail = dict(flag.detail or {})
        detail.pop("reviewer_note", None)
        flag.detail = detail
        views.rescore(self.repo, interview)
        recorder.record_event(
            self.repo.db, org_id=self.user.org_id, batch_id=flag.batch_id, action="reopened",
            user=self.user, interview=interview, flag=flag, from_status=from_status,
            to_status="open", note=(body.note or "").strip(), before=before)
        self.repo.commit()
        self.repo.refresh(flag)
        return views.flag_out(self.repo, flag)

    def add_note(self, interview_id: str, body: NoteIn) -> QCReviewEventOut:
        iv = self._interview(interview_id)
        note = (body.note or "").strip()
        if not note:
            raise ValidationException("A note cannot be empty.")
        flag = None
        if body.flag_id:
            flag = self.repo.get_flag(body.flag_id)
            if not flag or flag.interview_id != iv.id:
                raise ResourceNotFoundException("QCFlag", body.flag_id)
        ev = recorder.record_event(
            self.repo.db, org_id=self.user.org_id, batch_id=iv.batch_id, action="note",
            user=self.user, interview=iv, flag=flag, note=note, before=recorder.snapshot(iv))
        self.repo.commit()
        self.repo.refresh(ev)
        return QCReviewEventOut.model_validate(ev)

    def exclude_interview(self, interview_id: str, body: InterviewExcludeIn) -> InterviewDetailOut:
        iv = self._interview(interview_id)
        reason = (body.reason or "").strip()
        if not reason:
            raise ValidationException("A reason is required to exclude an interview from the dataset.",
                                      {"field": "reason"})
        if views.exclusion_state(self.repo.events_for_interview(iv.id))[0]:
            raise BusinessRuleViolationException("already_excluded", "Interview is already excluded.")
        recorder.record_event(
            self.repo.db, org_id=self.user.org_id, batch_id=iv.batch_id, action="interview_excluded",
            user=self.user, interview=iv, note=reason, before=recorder.snapshot(iv))
        self.repo.commit()
        from ..service import FieldworkQCService
        return FieldworkQCService(self.repo, self.user).get_interview(iv.id)

    def reinstate_interview(self, interview_id: str, body: InterviewReinstateIn) -> InterviewDetailOut:
        iv = self._interview(interview_id)
        if not views.exclusion_state(self.repo.events_for_interview(iv.id))[0]:
            raise BusinessRuleViolationException("not_excluded", "Interview is not excluded.")
        recorder.record_event(
            self.repo.db, org_id=self.user.org_id, batch_id=iv.batch_id,
            action="interview_reinstated", user=self.user, interview=iv,
            note=(body.reason or "").strip(), before=recorder.snapshot(iv))
        self.repo.commit()
        from ..service import FieldworkQCService
        return FieldworkQCService(self.repo, self.user).get_interview(iv.id)

    def update_rules(self, batch_id: str, body: RulesUpdateIn) -> FieldworkBatchOut:
        """Change a batch's thresholds. Does not re-run the checks; the event
        records the old/new rules so the report can show what applied when."""
        batch = self._batch(batch_id)
        if not isinstance(body.rules, dict):
            raise ValidationException("rules must be an object")
        interviews = self.repo.all_interviews(batch_id)
        qc_setup.validate_rules(body.rules, {k for iv in interviews for k in (iv.answers or {})})
        old = engine.resolve_rules(batch.rules, interviews)
        new = engine.resolve_rules(body.rules, interviews)
        changed = {k: {"from": old.get(k), "to": new.get(k)}
                   for k in sorted(set(old) | set(new)) if old.get(k) != new.get(k)}
        batch.rules = body.rules
        recorder.record_event(
            self.repo.db, org_id=self.user.org_id, batch_id=batch.id, action="rules_changed",
            user=self.user, note=(body.reason or "").strip(),
            meta={"changed": changed, "rules_hash_before": recorder.rules_hash(old),
                  "rules_hash_after": recorder.rules_hash(new),
                  "rerun_required": bool(changed)})
        self.repo.commit()
        self.repo.refresh(batch)
        return FieldworkBatchOut.model_validate(batch)
