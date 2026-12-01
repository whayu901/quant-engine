"""Background download of a meeting recording; hands over to the normal ASR task afterwards."""

from __future__ import annotations

from ...celery_app import celery_app
from ... import models
from ...storage import storage
from ..transcripts.service import AUDIO_EXT, MAX_MEDIA_BYTES, VIDEO_EXT
from . import providers
from .connections import valid_access_token
from .models import OAuthConnection
from .providers.base import ProviderError
from .repository import ConnectionRepository


def _session():
    from ... import tasks as core_tasks  # same session factory the ASR task uses (patched in tests)
    return core_tasks.SessionLocal()


def _fail(db, transcript_id: str, message: str) -> None:
    db.rollback()
    t = db.get(models.Transcript, transcript_id)
    if not t:
        return
    media = db.get(models.MediaAsset, t.source_media_id) if t.source_media_id else None
    if media and not media.storage_key:       # nothing was stored: a later "retry" would have no file
        t.source_media_id = None
        db.flush()
        db.delete(media)
    t.transcription_status = "error"
    t.transcription_error = message[:1000]
    db.commit()


@celery_app.task(name="import_meeting_recording")
def import_meeting_recording(transcript_id: str, connection_id: str, recording_id: str,
                             title_given: bool = False):
    """Download the recording into storage, then queue transcription (`transcribe_media`)."""
    db = _session()
    try:
        t = db.get(models.Transcript, transcript_id)
        conn = db.get(OAuthConnection, connection_id)
        if not t or not t.source_media_id:
            return
        if not conn:
            return _fail(db, transcript_id, "The connection was removed. Reconnect and import again.")
        media = db.get(models.MediaAsset, t.source_media_id)
        provider = providers.build_provider(conn.provider)
        try:
            token = valid_access_token(ConnectionRepository(db, conn.org_id), conn, provider)
            dl = provider.download_recording(token, recording_id, MAX_MEDIA_BYTES)
        except ProviderError as e:
            return _fail(db, transcript_id, e.message)
        if not dl.data:
            return _fail(db, transcript_id, "The downloaded recording is empty. Try again later.")

        name = dl.filename.lower()
        kind = "video" if (dl.content_type.startswith("video/") or name.endswith(VIDEO_EXT)) \
            else "audio" if (dl.content_type.startswith("audio/") or name.endswith(AUDIO_EXT)) else "video"
        media.filename, media.content_type, media.kind = dl.filename, dl.content_type or None, kind
        media.storage_key = storage.save(f"{t.org_id}/{media.id}/{dl.filename}", dl.data)
        if not title_given and dl.title:
            t.title = dl.title[:255]
        t.source_filename = dl.filename[:255]
        db.commit()
    except Exception as e:  # noqa
        return _fail(db, transcript_id, f"Import failed: {e}")
    finally:
        db.close()
    from ... import tasks as core_tasks
    core_tasks.transcribe_media.delay(transcript_id)
