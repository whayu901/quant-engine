"""Fieldwork QC audit — View layer: audit-event queries, ISO 20252 audit report
downloads, and the non-decision review actions. There is deliberately NO update
or delete route for events (append-only)."""

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from ... import models, schemas
from ...database import get_db
from ...deps import get_current_user, require_role
from .audit.schemas import AuditReportOut
from .audit.service import QCAuditService
from .repository import FieldworkRepository
from .schemas import (
    FieldworkBatchOut, FlagReopenIn, InterviewDetailOut, InterviewExcludeIn,
    InterviewReinstateIn, NoteIn, QCFlagOut, QCReviewEventOut, RulesUpdateIn,
)

router = APIRouter(prefix="/api/v1/fieldwork-qc", tags=["fieldwork-qc-audit"])

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

_writer = require_role("admin", "researcher")


def reader_service(user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> QCAuditService:
    return QCAuditService(FieldworkRepository(db, user.org_id), user)


def writer_service(user: models.User = Depends(_writer),
                   db: Session = Depends(get_db)) -> QCAuditService:
    return QCAuditService(FieldworkRepository(db, user.org_id), user)


@router.get("/batches/{batch_id}/audit-events",
            response_model=schemas.PaginatedResponse[QCReviewEventOut])
def list_audit_events(batch_id: str,
                      interviewer_id: str = Query(None), check: str = Query(None),
                      action: str = Query(None), actor_id: str = Query(None),
                      interview_id: str = Query(None),
                      skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                      svc: QCAuditService = Depends(reader_service)):
    return svc.list_events(batch_id, interviewer_id=interviewer_id, check=check, action=action,
                           actor_id=actor_id, interview_id=interview_id, skip=skip, limit=limit)


@router.get("/interviews/{interview_id}/history", response_model=list[QCReviewEventOut])
def interview_history(interview_id: str, svc: QCAuditService = Depends(reader_service)):
    return svc.interview_history(interview_id)


@router.get("/batches/{batch_id}/audit-report", response_model=AuditReportOut)
def audit_report(batch_id: str, svc: QCAuditService = Depends(reader_service)):
    return svc.report(batch_id)


@router.get("/batches/{batch_id}/audit-report.docx")
def audit_report_docx(batch_id: str, svc: QCAuditService = Depends(reader_service)):
    data, filename = svc.report_docx(batch_id)
    return Response(content=data, media_type=DOCX,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/batches/{batch_id}/audit-report.xlsx")
def audit_report_xlsx(batch_id: str, svc: QCAuditService = Depends(reader_service)):
    data, filename = svc.report_xlsx(batch_id)
    return Response(content=data, media_type=XLSX,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.post("/flags/{flag_id}/reopen", response_model=QCFlagOut)
def reopen_flag(flag_id: str, body: FlagReopenIn, svc: QCAuditService = Depends(writer_service)):
    return svc.reopen_flag(flag_id, body)


@router.post("/interviews/{interview_id}/notes", response_model=QCReviewEventOut)
def add_note(interview_id: str, body: NoteIn, svc: QCAuditService = Depends(writer_service)):
    return svc.add_note(interview_id, body)


@router.post("/interviews/{interview_id}/exclude", response_model=InterviewDetailOut)
def exclude_interview(interview_id: str, body: InterviewExcludeIn,
                      svc: QCAuditService = Depends(writer_service)):
    return svc.exclude_interview(interview_id, body)


@router.post("/interviews/{interview_id}/reinstate", response_model=InterviewDetailOut)
def reinstate_interview(interview_id: str, body: InterviewReinstateIn,
                        svc: QCAuditService = Depends(writer_service)):
    return svc.reinstate_interview(interview_id, body)


@router.put("/batches/{batch_id}/rules", response_model=FieldworkBatchOut)
def update_rules(batch_id: str, body: RulesUpdateIn, svc: QCAuditService = Depends(writer_service)):
    return svc.update_rules(batch_id, body)
