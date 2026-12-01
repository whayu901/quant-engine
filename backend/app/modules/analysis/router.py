"""Analysis — View layer: analysis grids (1c) and content analysis reports (1d)."""

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from ... import models
from ...database import get_db
from ...deps import get_current_user, require_role
from .repository import AnalysisRepository
from .schemas import GridCreateIn, GridDetailOut, GridSummaryOut, GridUpdateIn, ReportOut
from .service import AnalysisService

router = APIRouter(tags=["analysis-grids"])

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


def _service(user: models.User, db: Session) -> AnalysisService:
    return AnalysisService(AnalysisRepository(db, user.org_id), user)


def reader_service(user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> AnalysisService:
    return _service(user, db)


def writer_service(user: models.User = Depends(require_role("admin", "researcher")),
                   db: Session = Depends(get_db)) -> AnalysisService:
    return _service(user, db)


@router.post("/projects/{project_id}/grids", response_model=GridSummaryOut)
def create_grid(project_id: str, body: GridCreateIn, svc: AnalysisService = Depends(writer_service)):
    """Create a grid (research questions x participants) and start analysing it."""
    return svc.create(project_id, body)


@router.get("/projects/{project_id}/grids", response_model=list[GridSummaryOut])
def list_grids(project_id: str, svc: AnalysisService = Depends(reader_service)):
    return svc.list(project_id)


@router.get("/grids/{grid_id}", response_model=GridDetailOut)
def get_grid(grid_id: str, svc: AnalysisService = Depends(reader_service)):
    """Questions, participants and every cell with its verbatim citations."""
    return svc.get(grid_id)


@router.patch("/grids/{grid_id}", response_model=GridSummaryOut)
def update_grid(grid_id: str, body: GridUpdateIn, svc: AnalysisService = Depends(writer_service)):
    """Rename, or change the questions (clears results; run again)."""
    return svc.update(grid_id, body)


@router.post("/grids/{grid_id}/run", response_model=GridSummaryOut)
def run_grid(grid_id: str, svc: AnalysisService = Depends(writer_service)):
    return svc.run(grid_id)


@router.delete("/grids/{grid_id}")
def delete_grid(grid_id: str, svc: AnalysisService = Depends(writer_service)):
    return svc.delete(grid_id)


@router.get("/grids/{grid_id}/report", response_model=ReportOut)
def get_report(grid_id: str, svc: AnalysisService = Depends(reader_service)):
    """Question-by-question content analysis with key points and supporting quotes."""
    return svc.report(grid_id)


@router.get("/grids/{grid_id}/report.docx")
def download_report(grid_id: str, mask_pii: bool = Query(False, description="Mask personal data (UU PDP)"),
                    svc: AnalysisService = Depends(reader_service)):
    data, filename = svc.report_docx(grid_id, mask_pii)
    return Response(content=data, media_type=DOCX,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/grids/{grid_id}/report.pptx")
def download_deck(grid_id: str, mask_pii: bool = Query(False, description="Mask personal data (UU PDP)"),
                  svc: AnalysisService = Depends(reader_service)):
    data, filename = svc.report_pptx(grid_id, mask_pii)
    return Response(content=data, media_type=PPTX,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
