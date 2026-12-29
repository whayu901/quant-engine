"""Fieldwork QC — ViewModel layer: business operations for the QC module.

The router (View) calls one method per endpoint and returns whatever comes back.
This class decides *what happens*: tenant checks, state transitions, dispatching
jobs, re-scoring. It talks to the database only through `FieldworkRepository`,
returns Pydantic DTOs (never ORM objects), and raises domain exceptions from
`app.core.exceptions` (never `HTTPException`).
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from ... import models as core_models, schemas as core_schemas
from ...core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
    BusinessRuleViolationException,
)
from ...models import _uid
from ...models_phase1 import ImportJob
from ...storage import storage
from . import engine, qc_setup
from .audit import recorder, views as audit_views
from .models import FieldworkBatch
from .repository import FieldworkRepository
from .schemas import (
    BatchSetupOut,
    FieldworkBatchIn,
    FieldworkBatchOut,
    FieldworkImportOut,
    FieldworkReportOut,
    FlagResolveIn,
    InterviewDetailOut,
    InterviewOut,
    InterviewerScoreOut,
    QCFlagOut,
)

ALLOWED_IMPORT_EXT = (".csv", ".xlsx", ".xlsm", ".xls")
REVIEW_DECISIONS = ("confirmed", "dismissed")


def _tasks():
    # Imported lazily: app.tasks imports this module's models, so a top-level
    # import here would be circular.
    from ... import tasks
    return tasks


class FieldworkQCService:
    def __init__(self, repo: FieldworkRepository, user: core_models.User):
        self.repo = repo
        self.user = user

    # --- guards ---------------------------------------------------------------

    def _batch(self, batch_id: str) -> FieldworkBatch:
        batch = self.repo.get_batch(batch_id)
        if not batch:
            raise ResourceNotFoundException("FieldworkBatch", batch_id)
        return batch

    def _interview(self, interview_id: str):
        iv = self.repo.get_interview(interview_id)
        if not iv:
            raise ResourceNotFoundException("Interview", interview_id)
        return iv

    def _detail(self, interview) -> InterviewDetailOut:
        out = InterviewDetailOut.model_validate(interview)
        flags = self.repo.flags_for_interview(interview.id)
        names = self.repo.user_names([f.reviewer_id for f in flags])
        out.flags = [audit_views.flag_out(self.repo, f, names) for f in flags]
        out.history, out.excluded, out.exclusion_reason = audit_views.history(
            self.repo, interview, flags)
        return out

    def _import_out(self, job: ImportJob, batch_id: str) -> FieldworkImportOut:
        return FieldworkImportOut(
            import_job_id=job.id, batch_id=batch_id, status=job.status,
            result_summary=job.result_summary, error=job.error,
        )

    # --- batches -----------------------------------------------------------------

    def create_batch(self, body: FieldworkBatchIn) -> FieldworkBatchOut:
        if not self.repo.get_project(body.project_id):
            raise ResourceNotFoundException("Project", body.project_id)
        batch = FieldworkBatch(
            org_id=self.user.org_id, project_id=body.project_id,
            market_id=body.market_id, integration_id=body.integration_id,
            name=body.name, source=body.source, rules=body.rules, status="pending",
        )
        self.repo.add(batch)
        self.repo.commit()
        self.repo.refresh(batch)
        return FieldworkBatchOut.model_validate(batch)

    def list_batches(self, project_id: Optional[str], skip: int, limit: int):
        items, total = self.repo.list_batches(project_id, skip, limit)
        return core_schemas.PaginatedResponse[FieldworkBatchOut](
            items=[FieldworkBatchOut.model_validate(b) for b in items],
            total=total, skip=skip, limit=limit, has_more=(skip + limit) < total,
        )

    def get_batch(self, batch_id: str) -> FieldworkBatchOut:
        return FieldworkBatchOut.model_validate(self._batch(batch_id))

    def get_setup(self, batch_id: str) -> BatchSetupOut:
        """The batch's questionnaire, the rules in effect, and which checks can run."""
        batch = self._batch(batch_id)
        interviews = self.repo.all_interviews(batch_id)
        rules = engine.resolve_rules(batch.rules, interviews)
        return BatchSetupOut(
            batch_id=batch.id, rules=rules, checks=engine.check_status(interviews, rules),
            reviewed_flags=sum(1 for f in self.repo.flags_for_batch(batch_id) if f.status != "open"),
            **qc_setup.describe(interviews),
        )

    def run_batch(self, batch_id: str) -> FieldworkBatchOut:
        """Run the QC detectors over a batch (async, idempotent)."""
        batch = self._batch(batch_id)
        batch.status = "running"
        self.repo.commit()
        _tasks().run_fieldwork_qc.delay(batch_id, self.user.id)
        self.repo.refresh(batch)
        return FieldworkBatchOut.model_validate(batch)

    # --- imports -------------------------------------------------------------------

    def import_file(self, batch_id: str, filename: str, content: bytes) -> FieldworkImportOut:
        """Store an uploaded CSV/XLSX and dispatch the import job.

        In dev (Celery eager) the job runs inline, so the response already
        carries the import counts.
        """
        batch = self._batch(batch_id)
        if not (filename or "").lower().endswith(ALLOWED_IMPORT_EXT):
            raise BusinessRuleViolationException(
                "import_file_type", f"Unsupported file type; expected one of {ALLOWED_IMPORT_EXT}")
        if not content:
            raise BusinessRuleViolationException("import_file_empty", "Empty file")

        storage_key = f"fieldwork/{self.user.org_id}/{batch_id}/{_uid()}_{filename}"
        storage.save(storage_key, content)

        job = ImportJob(org_id=self.user.org_id, project_id=batch.project_id,
                        batch_id=batch_id, source=batch.source, status="pending",
                        payload_ref=storage_key)
        self.repo.add(job)
        batch.status = "importing"
        self.repo.commit()
        self.repo.refresh(job)

        _tasks().import_fieldwork_batch.delay(job.id)
        self.repo.refresh(job)
        return self._import_out(job, batch_id)

    def import_from_integration(self, batch_id: str, integration_id: str) -> FieldworkImportOut:
        """Pull interview rows from a registered Integration into a batch.

        Provider errors surface as job.status='failed' (not HTTP 500); callers
        inspect the returned status and error fields.
        """
        batch = self._batch(batch_id)
        integration = self.repo.get_integration(integration_id)
        if not integration:
            raise ResourceNotFoundException("Integration", integration_id)

        job = ImportJob(org_id=self.user.org_id, project_id=batch.project_id,
                        batch_id=batch_id, integration_id=integration.id,
                        source=integration.kind, status="pending")
        self.repo.add(job)
        batch.status = "importing"
        self.repo.commit()
        self.repo.refresh(job)

        job_id = job.id
        _tasks().import_fieldwork_batch.delay(job_id)
        # Re-fetch by PK: on the failure path the task rolls back and re-commits,
        # which expunges the original instance.
        return self._import_out(self.repo.get_import_job(job_id), batch_id)

    # --- interviews ---------------------------------------------------------------------

    def list_interviews(self, batch_id: str, status: Optional[str], skip: int, limit: int):
        self._batch(batch_id)
        items, total = self.repo.list_interviews(batch_id, status, skip, limit)
        return core_schemas.PaginatedResponse[InterviewOut](
            items=[InterviewOut.model_validate(i) for i in items],
            total=total, skip=skip, limit=limit, has_more=(skip + limit) < total,
        )

    def get_interview(self, interview_id: str) -> InterviewDetailOut:
        return self._detail(self._interview(interview_id))

    def verify_audio(self, interview_id: str) -> InterviewDetailOut:
        """Trigger the audio-vs-answers check; idempotent, degrades without audio."""
        self._interview(interview_id)
        _tasks().verify_interview_audio.delay(interview_id)
        iv = self.repo.get_interview(interview_id)
        self.repo.refresh(iv)
        return self._detail(iv)

    # --- review & reporting ----------------------------------------------------------------

    def list_interviewers(self, batch_id: str) -> list[InterviewerScoreOut]:
        self._batch(batch_id)
        return [InterviewerScoreOut.model_validate(s)
                for s in self.repo.interviewer_scores(batch_id)]

    def get_report(self, batch_id: str) -> FieldworkReportOut:
        self._batch(batch_id)
        report = engine.build_report(self.repo.all_interviews(batch_id),
                                     self.repo.active_checks_by_interview(batch_id))
        return FieldworkReportOut.model_validate(report)

    def resolve_flag(self, flag_id: str, body: FlagResolveIn) -> QCFlagOut:
        """Reviewer decision on a flag; re-scores the interview from its
        non-dismissed flags (dismiss them all and it falls back to `pass`).

        Records one append-only audit event (actor, time, reason, status
        before/after). Dismissing a critical flag requires a written reason.
        """
        if body.status not in REVIEW_DECISIONS:
            raise ValidationException("status must be 'confirmed' or 'dismissed'")

        flag = self.repo.get_flag(flag_id)
        if not flag:
            raise ResourceNotFoundException("QCFlag", flag_id)
        note = (body.note or "").strip()
        if body.status == "dismissed" and flag.severity == "critical" and not note:
            raise ValidationException(
                "A written reason is required to dismiss a critical flag.",
                {"field": "note", "flag_id": flag.id, "severity": flag.severity})

        interview = self.repo.get_interview(flag.interview_id)
        before = recorder.snapshot(interview)
        from_status = flag.status
        flag.status = body.status
        flag.reviewer_id = self.user.id
        flag.reviewed_at = datetime.utcnow()
        detail = dict(flag.detail or {})
        if note:
            detail["reviewer_note"] = note
        else:
            detail.pop("reviewer_note", None)   # never keep a stale reason from an earlier decision
        flag.detail = detail

        # Filter in Python so the just-updated flag counts regardless of autoflush.
        audit_views.rescore(self.repo, interview)
        recorder.record_event(
            self.repo.db, org_id=self.user.org_id, batch_id=flag.batch_id, action=body.status,
            user=self.user, interview=interview, flag=flag, from_status=from_status,
            to_status=body.status, note=note, before=before)

        self.repo.commit()
        self.repo.refresh(flag)
        return audit_views.flag_out(self.repo, flag)
