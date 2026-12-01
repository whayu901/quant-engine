"""Chat — DTOs (ViewModel layer)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..analysis.schemas import CitationOut


class ChatCreateIn(BaseModel):
    title: Optional[str] = Field(None, max_length=200)


class MessageIn(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)


class ChatSessionOut(BaseModel):
    id: str
    project_id: str
    title: str
    message_count: int
    created_at: datetime
    updated_at: Optional[datetime] = None


class ChatMessageOut(BaseModel):
    id: str
    role: Literal["user", "assistant"]
    content: str
    citations: list[CitationOut] = []      # marker [n] in content = citations[n-1]
    created_at: datetime


class ChatDetailOut(ChatSessionOut):
    mode: Literal["claude", "gemini", "extractive"]  # what new answers will use
    interviews: int                        # ready interviews in the corpus
    messages: list[ChatMessageOut]
