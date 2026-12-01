"""Integrations — Model layer: tenant-scoped persistence for OAuth connections."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from .models import OAuthConnection


class ConnectionRepository:
    def __init__(self, db: Session, org_id: str):
        self.db = db
        self.org_id = org_id

    def get(self, user_id: str, provider: str) -> Optional[OAuthConnection]:
        return (self.db.query(OAuthConnection)
                .filter(OAuthConnection.org_id == self.org_id,
                        OAuthConnection.user_id == user_id,
                        OAuthConnection.provider == provider)
                .first())

    def get_by_id(self, connection_id: str) -> Optional[OAuthConnection]:
        c = self.db.get(OAuthConnection, connection_id)
        return c if c and c.org_id == self.org_id else None

    def upsert(self, user_id: str, provider: str, **fields) -> OAuthConnection:
        conn = self.get(user_id, provider)
        if conn is None:
            conn = OAuthConnection(org_id=self.org_id, user_id=user_id, provider=provider, **fields)
            self.db.add(conn)
        else:
            for k, v in fields.items():
                setattr(conn, k, v)
        self.db.commit()
        self.db.refresh(conn)
        return conn

    def delete(self, conn: OAuthConnection) -> None:
        self.db.delete(conn)
        self.db.commit()

    def commit(self) -> None:
        self.db.commit()
