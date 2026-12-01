"""Transcripts — View layer: HTTP endpoints only (paths unchanged from routers/transcripts.py)."""

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ... import models, schemas
from ...database import get_db
from ...deps import get_current_user, require_role
from .repository import TranscriptRepository
from .schemas import (
    MaskedTranscriptOut, PiiReportOut, PiiTermsIn, PiiTermsOut, SpeakerRolesIn, TranscriptDetailOut,
    TranslationDetailOut, TranslationOut, TranslationRequestIn,
)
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


# --- PII masking (UU PDP) ---------------------------------------------------------------

@router.get("/transcripts/{transcript_id}/pii", response_model=PiiReportOut)
def pii_report(transcript_id: str, svc: TranscriptService = Depends(writer_service)):
    """Detected personal data: counts per type + every finding (with the original span). Researchers/admins."""
    return svc.pii_report(transcript_id)


@router.get("/transcripts/{transcript_id}/masked", response_model=MaskedTranscriptOut)
def masked_transcript(transcript_id: str, svc: TranscriptService = Depends(reader_service)):
    """Segments with PII replaced by placeholders and speakers anonymised, plus the PII counts."""
    return svc.masked_view(transcript_id)


@router.get("/projects/{project_id}/pii-terms", response_model=PiiTermsOut)
def get_pii_terms(project_id: str, svc: TranscriptService = Depends(writer_service)):
    return svc.get_pii_terms(project_id)


@router.put("/projects/{project_id}/pii-terms", response_model=PiiTermsOut)
def set_pii_terms(project_id: str, body: PiiTermsIn, svc: TranscriptService = Depends(writer_service)):
    """Custom terms (client / code names) that are always masked in this project."""
    return svc.set_pii_terms(project_id, body.terms)


# --- translation (Bahasa Indonesia <-> English) -------------------------------------------

@router.post("/transcripts/{transcript_id}/translations", response_model=TranslationOut)
def request_translation(transcript_id: str, body: TranslationRequestIn,
                        svc: TranscriptService = Depends(writer_service)):
    """Queue a translation job (needs an AI provider). Re-requesting overwrites the previous result."""
    return svc.request_translation(transcript_id, body.target)


@router.get("/transcripts/{transcript_id}/translations", response_model=list[TranslationOut])
def list_translations(transcript_id: str, svc: TranscriptService = Depends(reader_service)):
    return svc.list_translations(transcript_id)


@router.get("/transcripts/{transcript_id}/translations/{language}", response_model=TranslationDetailOut)
def get_translation(transcript_id: str, language: str, svc: TranscriptService = Depends(reader_service)):
    """Translated turns, aligned with the original by `idx`."""
    return svc.get_translation(transcript_id, language)
