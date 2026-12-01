"""Chat — View layer: project chat sessions (1e)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ... import models
from ...database import get_db
from ...deps import get_current_user
from .repository import ChatRepository
from .schemas import ChatCreateIn, ChatDetailOut, ChatSessionOut, MessageIn
from .service import ChatService

router = APIRouter(tags=["project-chat"])


def chat_service(user: models.User = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> ChatService:
    # Chats are personal and read-only towards the data, so every role may use them.
    return ChatService(ChatRepository(db, user.org_id, user.id), user)


@router.get("/projects/{project_id}/chats", response_model=list[ChatSessionOut])
def list_chats(project_id: str, svc: ChatService = Depends(chat_service)):
    return svc.list(project_id)


@router.post("/projects/{project_id}/chats", response_model=ChatSessionOut)
def create_chat(project_id: str, body: ChatCreateIn, svc: ChatService = Depends(chat_service)):
    return svc.create(project_id, body)


@router.get("/chats/{chat_id}", response_model=ChatDetailOut)
def get_chat(chat_id: str, svc: ChatService = Depends(chat_service)):
    return svc.get(chat_id)


@router.post("/chats/{chat_id}/messages", response_model=ChatDetailOut)
def send_message(chat_id: str, body: MessageIn, svc: ChatService = Depends(chat_service)):
    """Ask a question; the answer comes back with [n] markers resolved to quotes."""
    return svc.send(chat_id, body)


@router.delete("/chats/{chat_id}")
def delete_chat(chat_id: str, svc: ChatService = Depends(chat_service)):
    return svc.delete(chat_id)
