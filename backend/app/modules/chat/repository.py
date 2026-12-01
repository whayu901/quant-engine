"""Chat — Model layer: chat sessions/messages (existing chat_sessions / chat_messages tables)
plus the project's ready transcripts that form the chat corpus."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from ... import models
from ...models_phase3 import ChatMessage, ChatSession
from ..analysis.repository import READY_STATUSES


class ChatRepository:
    def __init__(self, db: Session, org_id: str, user_id: str):
        self.db = db
        self.org_id = org_id
        self.user_id = user_id

    def get_project(self, project_id: str) -> Optional[models.Project]:
        p = self.db.get(models.Project, project_id)
        return p if p and p.org_id == self.org_id else None

    def ready_transcripts(self, project_id: str) -> list[models.Transcript]:
        ts = (self.db.query(models.Transcript)
              .filter(models.Transcript.org_id == self.org_id,
                      models.Transcript.project_id == project_id,
                      models.Transcript.transcription_status.in_(READY_STATUSES))
              .order_by(models.Transcript.created_at.asc())
              .all())
        return [t for t in ts if t.segments]

    def all_transcripts(self, project_id: str) -> dict[str, models.Transcript]:
        rows = (self.db.query(models.Transcript)
                .filter(models.Transcript.org_id == self.org_id, models.Transcript.project_id == project_id)
                .all())
        return {t.id: t for t in rows}

    # Sessions are personal: a user sees only their own chats in a project.
    def get_session(self, session_id: str) -> Optional[ChatSession]:
        s = self.db.get(ChatSession, session_id)
        return s if s and s.org_id == self.org_id and s.user_id == self.user_id else None

    def list_sessions(self, project_id: str) -> list[ChatSession]:
        return (self.db.query(ChatSession)
                .filter(ChatSession.org_id == self.org_id, ChatSession.project_id == project_id,
                        ChatSession.user_id == self.user_id)
                .order_by(ChatSession.updated_at.desc())
                .all())

    def messages(self, session_id: str) -> list[ChatMessage]:
        return (self.db.query(ChatMessage)
                .filter(ChatMessage.session_id == session_id)
                .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
                .all())

    def delete_session(self, session: ChatSession) -> None:
        self.db.query(ChatMessage).filter(ChatMessage.session_id == session.id).delete(synchronize_session=False)
        self.db.delete(session)

    def add(self, obj) -> None:
        self.db.add(obj)

    def commit(self) -> None:
        self.db.commit()

    def refresh(self, obj) -> None:
        self.db.refresh(obj)
