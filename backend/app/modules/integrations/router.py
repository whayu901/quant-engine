"""Integrations — View layer: HTTP endpoints only."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ... import models, schemas
from ...core.exceptions import DomainException
from ...database import get_db
from ...deps import get_current_user, require_role
from .schemas import ConnectOut, ImportIn, IntegrationStatusOut, Provider, RecordingOut
from .service import IntegrationService, complete_callback, frontend_redirect

router = APIRouter(tags=["integrations"])


def reader_service(user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> IntegrationService:
    return IntegrationService(db, user)


def writer_service(user: models.User = Depends(require_role("admin", "researcher")),
                   db: Session = Depends(get_db)) -> IntegrationService:
    return IntegrationService(db, user)


@router.get("/integrations", response_model=list[IntegrationStatusOut])
def list_integrations(svc: IntegrationService = Depends(reader_service)):
    """Per provider: configured (client id/secret set) and connected. Never an error when unset."""
    return svc.status()


@router.get("/integrations/{provider}/connect", response_model=ConnectOut)
def connect(provider: Provider, svc: IntegrationService = Depends(writer_service)):
    return ConnectOut(auth_url=svc.connect_url(provider))


@router.get("/integrations/{provider}/callback", include_in_schema=False)
def callback(provider: Provider, code: Optional[str] = None, state: Optional[str] = None,
             error: Optional[str] = None, db: Session = Depends(get_db)):
    """Browser redirect from the provider (no Bearer header; the signed `state` identifies the user)."""
    if error:
        return RedirectResponse(frontend_redirect(integration_error=f"{provider}: {error}"))
    try:
        complete_callback(db, provider, code, state)
    except DomainException as e:
        return RedirectResponse(frontend_redirect(integration_error=e.message))
    return RedirectResponse(frontend_redirect(connected=provider))


@router.delete("/integrations/{provider}")
def disconnect(provider: Provider, svc: IntegrationService = Depends(writer_service)):
    return svc.disconnect(provider)


@router.get("/integrations/{provider}/recordings", response_model=list[RecordingOut])
def recordings(provider: Provider, days: int = Query(30, ge=1, le=90),
               svc: IntegrationService = Depends(writer_service)):
    return svc.recordings(provider, days)


@router.post("/projects/{project_id}/imports", response_model=schemas.TranscriptOut)
def import_interview(project_id: str, body: ImportIn,
                     svc: IntegrationService = Depends(writer_service)):
    """Import a Meet/Zoom recording (downloaded + transcribed) or its transcript as an interview."""
    return svc.import_recording(project_id, body)
