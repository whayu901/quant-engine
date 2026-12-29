"""Fieldwork QC — View layer: HTTP endpoints only.

Each endpoint: parse the request -> call one FieldworkQCService method -> return
its DTO. No queries, no business rules here (see service.py / repository.py).
Mutations require admin or researcher; everything is tenant-scoped in the service.
"""

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from ... import models, schemas
from ...database import get_db
from ...deps import get_current_user, require_role
from .repository import FieldworkRepository
from .schemas import (
    BatchSetupOut, FieldworkBatchIn, FieldworkBatchOut, FieldworkImportOut, FieldworkReportOut,
    FlagResolveIn, ImportFromIntegrationIn, InterviewDetailOut, InterviewOut,
    InterviewerScoreOut, QCFlagOut,
)
from .service import FieldworkQCService

router = APIRouter(prefix="/api/v1/fieldwork-qc", tags=["fieldwork-qc"])

_writer = require_role("admin", "researcher")


def _service(user: models.User, db: Session) -> FieldworkQCService:
    return FieldworkQCService(FieldworkRepository(db, user.org_id), user)


def reader_service(user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> FieldworkQCService:
    return _service(user, db)


def writer_service(user: models.User = Depends(_writer),
                   db: Session = Depends(get_db)) -> FieldworkQCService:
    return _service(user, db)


# --- batches ---------------------------------------------------------------------

@router.post("/batches", response_model=FieldworkBatchOut)
def create_batch(body: FieldworkBatchIn, svc: FieldworkQCService = Depends(writer_service)):
    return svc.create_batch(body)


@router.get("/batches", response_model=schemas.PaginatedResponse[FieldworkBatchOut])
def list_batches(project_id: str = Query(None, description="Filter by project"),
                 skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
                 svc: FieldworkQCService = Depends(reader_service)):
    return svc.list_batches(project_id, skip, limit)


@router.get("/batches/{batch_id}", response_model=FieldworkBatchOut)
def get_batch(batch_id: str, svc: FieldworkQCService = Depends(reader_service)):
    return svc.get_batch(batch_id)


@router.get("/batches/{batch_id}/setup", response_model=BatchSetupOut)
def get_batch_setup(batch_id: str, svc: FieldworkQCService = Depends(reader_service)):
    return svc.get_setup(batch_id)


@router.post("/batches/{batch_id}/import", response_model=FieldworkImportOut)
async def import_batch(batch_id: str, file: UploadFile = File(...),
                       svc: FieldworkQCService = Depends(writer_service)):
    return svc.import_file(batch_id, file.filename or "", await file.read())


@router.post("/batches/{batch_id}/import-from-integration", response_model=FieldworkImportOut)
def import_from_integration(batch_id: str, body: ImportFromIntegrationIn,
                            svc: FieldworkQCService = Depends(writer_service)):
    return svc.import_from_integration(batch_id, body.integration_id)


@router.post("/batches/{batch_id}/run", response_model=FieldworkBatchOut)
def run_batch(batch_id: str, svc: FieldworkQCService = Depends(writer_service)):
    return svc.run_batch(batch_id)


# --- interviews -------------------------------------------------------------------

@router.get("/batches/{batch_id}/interviews",
            response_model=schemas.PaginatedResponse[InterviewOut])
def list_interviews(batch_id: str,
                    status: str = Query(None, description="Filter by qc_status"),
                    skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
                    svc: FieldworkQCService = Depends(reader_service)):
    return svc.list_interviews(batch_id, status, skip, limit)


@router.get("/interviews/{interview_id}", response_model=InterviewDetailOut)
def get_interview(interview_id: str, svc: FieldworkQCService = Depends(reader_service)):
    return svc.get_interview(interview_id)


@router.post("/interviews/{interview_id}/verify-audio", response_model=InterviewDetailOut)
def verify_audio(interview_id: str, svc: FieldworkQCService = Depends(writer_service)):
    return svc.verify_audio(interview_id)


# --- review & reporting ------------------------------------------------------------

@router.get("/batches/{batch_id}/interviewers", response_model=list[InterviewerScoreOut])
def list_interviewers(batch_id: str, svc: FieldworkQCService = Depends(reader_service)):
    return svc.list_interviewers(batch_id)


@router.get("/batches/{batch_id}/report", response_model=FieldworkReportOut)
def get_report(batch_id: str, svc: FieldworkQCService = Depends(reader_service)):
    return svc.get_report(batch_id)


@router.post("/flags/{flag_id}/resolve", response_model=QCFlagOut)
def resolve_flag(flag_id: str, body: FlagResolveIn,
                 svc: FieldworkQCService = Depends(writer_service)):
    return svc.resolve_flag(flag_id, body)
