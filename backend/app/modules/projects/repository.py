"""Projects — Model layer. Tenant-scoped project queries."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ... import models


class ProjectRepository:
    def __init__(self, db: Session, org_id: str):
        self.db = db
        self.org_id = org_id

    def get(self, project_id: str) -> Optional[models.Project]:
        p = self.db.get(models.Project, project_id)
        return p if p and p.org_id == self.org_id else None

    def list(self, skip: int, limit: int) -> tuple[list[models.Project], int]:
        base = self.db.query(models.Project).filter(models.Project.org_id == self.org_id)
        total = base.with_entities(func.count(models.Project.id)).scalar()
        items = base.order_by(models.Project.created_at.desc()).offset(skip).limit(limit).all()
        return items, total

    def create(self, name: str, description: Optional[str], created_by: str) -> models.Project:
        p = models.Project(org_id=self.org_id, name=name, description=description,
                           created_by=created_by)
        self.db.add(p)
        self.db.commit()
        self.db.refresh(p)
        return p

    def delete(self, project: models.Project) -> None:
        self.db.delete(project)
        self.db.commit()
