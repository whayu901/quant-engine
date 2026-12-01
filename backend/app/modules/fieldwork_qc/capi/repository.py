"""Queries for saved import profiles + the batch/import-job writes the import needs.

Everything is scoped by ``org_id``; commits are the service's decision.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from ....models_phase1 import ImportJob
from ..models import FieldworkBatch
from .models import FieldworkImportProfile


class CapiRepository:
    def __init__(self, db: Session, org_id: str):
        self.db = db
        self.org_id = org_id

    def get_batch(self, batch_id: str) -> Optional[FieldworkBatch]:
        b = self.db.get(FieldworkBatch, batch_id)
        return b if b and b.org_id == self.org_id else None

    def list_profiles(self) -> list[FieldworkImportProfile]:
        return (self.db.query(FieldworkImportProfile)
                .filter(FieldworkImportProfile.org_id == self.org_id)
                .order_by(FieldworkImportProfile.created_at.desc()).all())

    def get_profile(self, profile_id: str) -> Optional[FieldworkImportProfile]:
        p = self.db.get(FieldworkImportProfile, profile_id)
        return p if p and p.org_id == self.org_id else None

    def get_profile_by_name(self, name: str) -> Optional[FieldworkImportProfile]:
        return (self.db.query(FieldworkImportProfile)
                .filter(FieldworkImportProfile.org_id == self.org_id,
                        FieldworkImportProfile.name == name).first())

    def add(self, obj) -> None:
        self.db.add(obj)

    def delete(self, obj) -> None:
        self.db.delete(obj)

    def commit(self) -> None:
        self.db.commit()

    def refresh(self, obj) -> None:
        self.db.refresh(obj)

    def new_import_job(self, **kwargs) -> ImportJob:
        job = ImportJob(org_id=self.org_id, **kwargs)
        self.db.add(job)
        return job
