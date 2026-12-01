"""Concepts — View layer: qualitative concept tests.

The legacy quantitative concept tests live under /api/v1/quant/..., so these root paths are free.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ... import models
from ...database import get_db
from ...deps import get_current_user, require_role
from .repository import ConceptRepository
from .schemas import ResultsOut, StudyCreateIn, StudyDetailOut, StudySummaryOut, StudyUpdateIn
from .service import ConceptService

router = APIRouter(tags=["concept-tests"])


def _service(user: models.User, db: Session) -> ConceptService:
    return ConceptService(ConceptRepository(db, user.org_id), user)


def reader_service(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)) -> ConceptService:
    return _service(user, db)


def writer_service(user: models.User = Depends(require_role("admin", "researcher")),
                   db: Session = Depends(get_db)) -> ConceptService:
    return _service(user, db)


@router.post("/projects/{project_id}/concept-tests", response_model=StudySummaryOut)
def create_study(project_id: str, body: StudyCreateIn, svc: ConceptService = Depends(writer_service)):
    """Create a concept test over ready interviews and start analysing it."""
    return svc.create(project_id, body)


@router.get("/projects/{project_id}/concept-tests", response_model=list[StudySummaryOut])
def list_studies(project_id: str, svc: ConceptService = Depends(reader_service)):
    return svc.list(project_id)


@router.get("/concept-tests/{study_id}", response_model=StudyDetailOut)
def get_study(study_id: str, svc: ConceptService = Depends(reader_service)):
    return svc.get(study_id)


@router.get("/concept-tests/{study_id}/results", response_model=ResultsOut)
def get_results(study_id: str, svc: ConceptService = Depends(reader_service)):
    """Scorecards, participant x concept matrix and overall preference, citations resolved to verbatim quotes."""
    return svc.results(study_id)


@router.patch("/concept-tests/{study_id}", response_model=StudyDetailOut)
def update_study(study_id: str, body: StudyUpdateIn, svc: ConceptService = Depends(writer_service)):
    """Rename, or change concepts / dimensions / interviews (clears results; run again)."""
    return svc.update(study_id, body)


@router.post("/concept-tests/{study_id}/run", response_model=StudySummaryOut)
def run_study(study_id: str, svc: ConceptService = Depends(writer_service)):
    return svc.run(study_id)


@router.delete("/concept-tests/{study_id}")
def delete_study(study_id: str, svc: ConceptService = Depends(writer_service)):
    return svc.delete(study_id)
