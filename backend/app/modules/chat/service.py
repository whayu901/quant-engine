"""Chat — ViewModel layer: project chat sessions with cited answers."""

from __future__ import annotations

import time
from datetime import datetime

from ... import models
from ...config import settings
from ...core.exceptions import (
    BusinessRuleViolationException, ExternalServiceException, ResourceNotFoundException,
)
from ...models_phase3 import ChatMessage, ChatSession
from ..analysis.runner import _friendly_error, build_docs
from ..analysis.service import Citations
from . import engine
from .repository import ChatRepository
from .schemas import ChatCreateIn, ChatDetailOut, ChatMessageOut, ChatSessionOut, MessageIn

DEFAULT_TITLE = "New chat"


class ChatService:
    def __init__(self, repo: ChatRepository, user: models.User):
        self.repo = repo
        self.user = user

    def _project(self, project_id: str) -> models.Project:
        p = self.repo.get_project(project_id)
        if not p:
            raise ResourceNotFoundException("Project", project_id)
        return p

    def _session(self, session_id: str) -> ChatSession:
        s = self.repo.get_session(session_id)
        if not s:
            raise ResourceNotFoundException("Chat", session_id)
        return s

    def _summary(self, s: ChatSession) -> ChatSessionOut:
        return ChatSessionOut(id=s.id, project_id=s.project_id, title=s.title or DEFAULT_TITLE,
                              message_count=s.total_messages or 0, created_at=s.created_at,
                              updated_at=s.updated_at)

    @staticmethod
    def _bot() -> engine.ChatBot:
        return engine.chatbot_for(settings.anthropic_api_key, settings.chat_model, settings.chat_effort)

    # --- sessions -----------------------------------------------------------------

    def list(self, project_id: str) -> list[ChatSessionOut]:
        self._project(project_id)
        return [self._summary(s) for s in self.repo.list_sessions(project_id)]

    def create(self, project_id: str, body: ChatCreateIn) -> ChatSessionOut:
        self._project(project_id)
        s = ChatSession(org_id=self.user.org_id, project_id=project_id, user_id=self.user.id,
                        title=(body.title or "").strip() or DEFAULT_TITLE, model=settings.chat_model,
                        total_messages=0, total_tokens=0)
        self.repo.add(s)
        self.repo.commit()
        self.repo.refresh(s)
        return self._summary(s)

    def get(self, session_id: str) -> ChatDetailOut:
        s = self._session(session_id)
        cites = Citations(self.repo.all_transcripts(s.project_id))
        msgs = [ChatMessageOut(id=m.id, role=m.role, content=m.content,
                               citations=cites.resolve(m.retrieved_chunks or []), created_at=m.created_at)
                for m in self.repo.messages(s.id) if m.role in ("user", "assistant")]
        return ChatDetailOut(**self._summary(s).model_dump(), mode=self._bot().mode,
                             interviews=len(self.repo.ready_transcripts(s.project_id)), messages=msgs)

    def delete(self, session_id: str) -> dict:
        self.repo.delete_session(self._session(session_id))
        self.repo.commit()
        return {"deleted": session_id}

    # --- asking -------------------------------------------------------------------

    def send(self, session_id: str, body: MessageIn) -> ChatDetailOut:
        """Answer a question from the project's interviews; the reply cites turns."""
        s = self._session(session_id)
        question = body.content.strip()
        if not question:
            raise BusinessRuleViolationException("chat_empty", "Ask a question first")

        transcripts = self.repo.ready_transcripts(s.project_id)
        if not transcripts:
            raise BusinessRuleViolationException(
                "chat_no_transcripts", "This project has no ready interviews to chat with yet.")
        docs = build_docs(transcripts)
        turns = [t for d in docs for t in d.turns]
        titles = {d.transcript_id: d.title for d in docs}
        history = [engine.ChatTurn(m.role, m.content) for m in self.repo.messages(s.id)
                   if m.role in ("user", "assistant")]

        started = time.time()
        try:
            reply = self._bot().answer(question, history, turns, titles)
        except Exception as exc:  # noqa: BLE001 — surfaced as a readable 502, nothing saved
            raise ExternalServiceException("anthropic", _friendly_error(exc)) from exc

        self.repo.add(ChatMessage(session_id=s.id, role="user", content=question))
        self.repo.add(ChatMessage(session_id=s.id, role="assistant", content=reply.text,
                                  retrieved_chunks=reply.citations, tokens_used=reply.tokens,
                                  processing_time_ms=int((time.time() - started) * 1000)))
        if (s.title or DEFAULT_TITLE) == DEFAULT_TITLE:
            s.title = question if len(question) <= 60 else question[:57].rsplit(" ", 1)[0] + "…"
        s.total_messages = (s.total_messages or 0) + 2
        s.total_tokens = (s.total_tokens or 0) + reply.tokens
        s.updated_at = datetime.utcnow()
        self.repo.commit()
        return self.get(s.id)
