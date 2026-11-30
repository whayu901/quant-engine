"""Auth — Model layer: user and org persistence."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from ... import models


class AuthRepository:
    def __init__(self, db: Session):
        self.db = db

    def find_user_by_email(self, email: str) -> Optional[models.User]:
        return self.db.query(models.User).filter(models.User.email == email.lower()).first()

    def create_org(self, name: str, plan: str) -> models.Org:
        org = models.Org(name=name, plan=plan)
        self.db.add(org)
        self.db.flush()
        return org

    def create_user(self, org_id: str, email: str, name: Optional[str],
                    hashed_password: str, role: str) -> models.User:
        user = models.User(org_id=org_id, email=email.lower(), name=name,
                           hashed_password=hashed_password, role=role)
        self.db.add(user)
        return user

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()

    def refresh(self, obj) -> None:
        self.db.refresh(obj)
