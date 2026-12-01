"""Clips — View layer: HTTP endpoints only."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ... import models
from ...database import get_db
from ...deps import get_current_user, require_role
from .repository import ClipRepository
from .schemas import (
    ClipCreateIn, ClipOut, ClipUpdateIn, ReelCreateIn, ReelDetailOut, ReelRenderIn, ReelSummaryOut,
    ReelUpdateIn,
)
from .service import ClipService

router = APIRouter(tags=["clips"])


def _service(user: models.User, db: Session) -> ClipService:
    return ClipService(ClipRepository(db, user.org_id), user)


def reader_service(user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> ClipService:
    return _service(user, db)


def writer_service(user: models.User = Depends(require_role("admin", "researcher")),
                   db: Session = Depends(get_db)) -> ClipService:
    return _service(user, db)


# --- clips ------------------------------------------------------------------------

@router.post("/transcripts/{transcript_id}/clips", response_model=ClipOut)
def create_clip(transcript_id: str, body: ClipCreateIn, svc: ClipService = Depends(writer_service)):
    """Save a clip from a turn range (start_idx..end_idx) or seconds; text-only transcripts get a quote clip."""
    return svc.create(transcript_id, body)


@router.get("/projects/{project_id}/clips", response_model=list[ClipOut])
def list_clips(project_id: str, transcript_id: Optional[str] = Query(None), tag: Optional[str] = Query(None),
               speaker: Optional[str] = Query(None), svc: ClipService = Depends(reader_service)):
    """Newest first; optional filters by interview, tag and speaker."""
    return svc.list(project_id, transcript_id, tag, speaker)


@router.get("/clips/{clip_id}", response_model=ClipOut)
def get_clip(clip_id: str, svc: ClipService = Depends(reader_service)):
    return svc.get(clip_id)


@router.patch("/clips/{clip_id}", response_model=ClipOut)
def update_clip(clip_id: str, body: ClipUpdateIn, svc: ClipService = Depends(writer_service)):
    return svc.update(clip_id, body)


@router.delete("/clips/{clip_id}")
def delete_clip(clip_id: str, svc: ClipService = Depends(writer_service)):
    return svc.delete(clip_id)


@router.get("/clips/{clip_id}/media")
def clip_media(clip_id: str, svc: ClipService = Depends(reader_service)):
    """The clip's audio/video segment (cut on first request, then cached; supports range requests)."""
    f = svc.media_file(clip_id)
    return FileResponse(f.path, media_type=f.content_type, filename=f.filename)


# --- reels ------------------------------------------------------------------------

@router.post("/projects/{project_id}/reels", response_model=ReelDetailOut)
def create_reel(project_id: str, body: ReelCreateIn, svc: ClipService = Depends(writer_service)):
    return svc.create_reel(project_id, body)


@router.get("/projects/{project_id}/reels", response_model=list[ReelSummaryOut])
def list_reels(project_id: str, svc: ClipService = Depends(reader_service)):
    return svc.list_reels(project_id)


@router.get("/reels/{reel_id}", response_model=ReelDetailOut)
def get_reel(reel_id: str, svc: ClipService = Depends(reader_service)):
    return svc.get_reel(reel_id)


@router.patch("/reels/{reel_id}", response_model=ReelDetailOut)
def update_reel(reel_id: str, body: ReelUpdateIn, svc: ClipService = Depends(writer_service)):
    """Rename, and/or send the full ordered `clip_ids` list to reorder, add or remove clips."""
    return svc.update_reel(reel_id, body)


@router.delete("/reels/{reel_id}")
def delete_reel(reel_id: str, svc: ClipService = Depends(writer_service)):
    return svc.delete_reel(reel_id)


@router.post("/reels/{reel_id}/render", response_model=ReelDetailOut)
def render_reel(reel_id: str, body: Optional[ReelRenderIn] = None, svc: ClipService = Depends(writer_service)):
    """Queue the render (poll GET /reels/{id} until status is ready or failed).
    `mask_pii` masks names etc. in the cards and captions (UU PDP); the audio itself is not altered."""
    return svc.render(reel_id, bool(body and body.mask_pii))


@router.get("/reels/{reel_id}/download")
def download_reel(reel_id: str, svc: ClipService = Depends(reader_service)):
    f = svc.download_file(reel_id)
    return FileResponse(f.path, media_type=f.content_type, filename=f.filename)
