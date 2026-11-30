"""Projects — ViewModel layer."""

from __future__ import annotations

from ... import models, schemas
from ...core.exceptions import ResourceNotFoundException
from .repository import ProjectRepository


class ProjectService:
    def __init__(self, repo: ProjectRepository, user: models.User):
        self.repo = repo
        self.user = user

    def _project(self, project_id: str) -> models.Project:
        p = self.repo.get(project_id)
        if not p:
            raise ResourceNotFoundException("Project", project_id)
        return p

    def create(self, body: schemas.ProjectIn) -> schemas.ProjectOut:
        p = self.repo.create(body.name, body.description, self.user.id)
        return schemas.ProjectOut.model_validate(p)

    def list(self, skip: int, limit: int) -> schemas.PaginatedResponse[schemas.ProjectOut]:
        items, total = self.repo.list(skip, limit)
        return schemas.PaginatedResponse[schemas.ProjectOut](
            items=[schemas.ProjectOut.model_validate(p) for p in items],
            total=total, skip=skip, limit=limit, has_more=(skip + limit) < total,
        )

    def get(self, project_id: str) -> schemas.ProjectOut:
        return schemas.ProjectOut.model_validate(self._project(project_id))

    def delete(self, project_id: str) -> dict:
        self.repo.delete(self._project(project_id))
        return {"deleted": project_id}
