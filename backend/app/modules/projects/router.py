"""Projects — View layer."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ... import models, schemas
from ...database import get_db
from ...deps import get_current_user, require_role
from .repository import ProjectRepository
from .service import ProjectService

router = APIRouter(prefix="/projects", tags=["projects"])


def _service(user: models.User, db: Session) -> ProjectService:
    return ProjectService(ProjectRepository(db, user.org_id), user)


def reader_service(user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> ProjectService:
    return _service(user, db)


def writer_service(user: models.User = Depends(require_role("admin", "researcher")),
                   db: Session = Depends(get_db)) -> ProjectService:
    return _service(user, db)


def admin_service(user: models.User = Depends(require_role("admin")),
                  db: Session = Depends(get_db)) -> ProjectService:
    return _service(user, db)


@router.post("", response_model=schemas.ProjectOut)
def create_project(body: schemas.ProjectIn, svc: ProjectService = Depends(writer_service)):
    return svc.create(body)


@router.get("", response_model=schemas.PaginatedResponse[schemas.ProjectOut])
def list_projects(skip: int = Query(0, ge=0, description="Number of items to skip"),
                  limit: int = Query(50, ge=1, le=100, description="Number of items to return"),
                  svc: ProjectService = Depends(reader_service)):
    return svc.list(skip, limit)


@router.get("/{project_id}", response_model=schemas.ProjectOut)
def get_project(project_id: str, svc: ProjectService = Depends(reader_service)):
    return svc.get(project_id)


@router.delete("/{project_id}")
def delete_project(project_id: str, svc: ProjectService = Depends(admin_service)):
    return svc.delete(project_id)
