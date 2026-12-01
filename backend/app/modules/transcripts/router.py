"""Transcripts — View layer: HTTP endpoints only (paths unchanged from routers/transcripts.py)."""

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ... import models, schemas
from ...database import get_db
from ...deps import get_current_user, require_role
from .repository import TranscriptRepository
from .schemas import SpeakerRolesIn, TranscriptDetailOut
from .service import TranscriptService

router = APIRouter(tags=["transcripts"])


def _service(user: models.User, db: Session) -> TranscriptService:
    return TranscriptService(TranscriptRepository(db, user.org_id), user)


def reader_service(user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> TranscriptService:
    return _service(user, db)


def writer_service(user: models.User = Depends(require_role("admin", "researcher")),
                   db: Session = Depends(get_db)) -> TranscriptService:
    return _service(user, db)


# --- ingest -----------------------------------------------------------------------

@router.post("/projects/{project_id}/media", response_model=schemas.TranscriptOut)
async def upload_media(project_id: str, file: UploadFile = File(...),
                       method: str = Query("FGD"), language: str = Query(""),
                       svc: TranscriptService = Depends(writer_service)):
    """Upload an audio/video recording; transcription runs in the background."""
    return svc.upload_media(project_id, file.filename or "recording", file.content_type or "",
                            await file.read(), method, language)


@router.post("/projects/{project_id}/transcripts", response_model=schemas.TranscriptOut)
def create_transcript(project_id: str, body: schemas.TranscriptIn,
                      svc: TranscriptService = Depends(writer_service)):
    """Paste a text transcript ("SPEAKER: text" lines become segments)."""
    return svc.create_text(project_id, body)


@router.post("/projects/{project_id}/transcripts/upload", response_model=schemas.TranscriptOut)
async def upload_transcript(project_id: str, file: UploadFile = File(...),
                            method: str = Query("FGD"),
                            svc: TranscriptService = Depends(writer_service)):
    """Upload a .txt / .docx transcript."""
    return svc.upload_text(project_id, file.filename or "transcript.txt", await file.read(), method)


# --- read -------------------------------------------------------------------------

@router.get("/projects/{project_id}/transcripts", response_model=list[schemas.TranscriptOut])
def list_transcripts(project_id: str, svc: TranscriptService = Depends(reader_service)):
    return svc.list(project_id)


@router.get("/transcripts/{transcript_id}", response_model=TranscriptDetailOut)
def get_transcript(transcript_id: str, svc: TranscriptService = Depends(reader_service)):
    """Transcript with segments, per-speaker roles/talk time and recording info."""
    return svc.get(transcript_id)


@router.get("/transcripts/{transcript_id}/media")
def get_recording(transcript_id: str, svc: TranscriptService = Depends(reader_service)):
    """Stream the source recording (supports range requests for seeking)."""
    f = svc.media_file(transcript_id)
    return FileResponse(f.path, media_type=f.content_type, filename=f.filename)


# --- edit -------------------------------------------------------------------------

@router.patch("/transcripts/{transcript_id}/speakers", response_model=TranscriptDetailOut)
def set_speaker_roles(transcript_id: str, body: SpeakerRolesIn,
                      svc: TranscriptService = Depends(writer_service)):
    return svc.set_speaker_roles(transcript_id, body)


@router.post("/transcripts/{transcript_id}/retry", response_model=schemas.TranscriptOut)
def retry_transcription(transcript_id: str, svc: TranscriptService = Depends(writer_service)):
    return svc.retry_transcription(transcript_id)


@router.delete("/transcripts/{transcript_id}")
def delete_transcript(transcript_id: str, svc: TranscriptService = Depends(writer_service)):
    return svc.delete(transcript_id)
