"""Transcripts — ViewModel layer.

Getting interviews into the platform (recording upload, text upload/paste), the
transcript itself (segments, speakers, roles) and access to the source recording.
Returns DTOs, raises domain exceptions, talks to the DB only via the repository.
"""

from __future__ import annotations

import io
import os
from dataclasses import dataclass
from typing import Optional

from ... import models
from ...core.exceptions import (
    BusinessRuleViolationException,
    PayloadTooLargeException,
    ResourceNotFoundException,
    ValidationException,
)
from ...schemas import SegmentOut, TranscriptIn, TranscriptOut
from ...storage import storage
from .dialogue import parse_dialogue, summarize_speakers
from .repository import TranscriptRepository
from .schemas import MediaInfoOut, SpeakerRolesIn, TranscriptDetailOut

MAX_MEDIA_BYTES = 500 * 1024 * 1024   # 500 MB
MAX_TEXT_BYTES = 10 * 1024 * 1024     # 10 MB
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".opus")
VIDEO_EXT = (".mp4", ".mov", ".webm", ".mkv")


@dataclass
class MediaFile:
    path: str
    content_type: str
    filename: str


def _tasks():
    from ... import tasks  # lazy: app.tasks imports models at import time
    return tasks


def _media_kind(filename: str, content_type: str) -> Optional[str]:
    ctype, name = (content_type or "").lower(), (filename or "").lower()
    if ctype.startswith("video/") or name.endswith(VIDEO_EXT):
        return "video"
    if ctype.startswith("audio/") or name.endswith(AUDIO_EXT):
        return "audio"
    return None


def _extract_text(filename: str, raw: bytes) -> str:
    if (filename or "").lower().endswith(".docx"):
        import docx
        return "\n".join(p.text for p in docx.Document(io.BytesIO(raw)).paragraphs)
    return raw.decode("utf-8", errors="ignore")


class TranscriptService:
    def __init__(self, repo: TranscriptRepository, user: models.User):
        self.repo = repo
        self.user = user

    # --- guards -------------------------------------------------------------

    def _project(self, project_id: str) -> models.Project:
        p = self.repo.get_project(project_id)
        if not p:
            raise ResourceNotFoundException("Project", project_id)
        return p

    def _transcript(self, transcript_id: str) -> models.Transcript:
        t = self.repo.get(transcript_id)
        if not t:
            raise ResourceNotFoundException("Transcript", transcript_id)
        return t

    @staticmethod
    def _check_size(raw: bytes, limit: int) -> None:
        if not raw:
            raise BusinessRuleViolationException("upload_empty", "Empty file")
        if len(raw) > limit:
            raise PayloadTooLargeException(f"File too large. Maximum size is {limit // (1024 * 1024)}MB")

    # --- ingest ---------------------------------------------------------------

    def upload_media(self, project_id: str, filename: str, content_type: str, raw: bytes,
                     method: str = "FGD", language: str = "") -> TranscriptOut:
        """Store a recording and queue transcription (ASR + diarization)."""
        self._project(project_id)
        kind = _media_kind(filename, content_type)
        if not kind:
            raise BusinessRuleViolationException("media_type", "Expected an audio or video file")
        self._check_size(raw, MAX_MEDIA_BYTES)

        media = self.repo.add_media(project_id=project_id, filename=filename,
                                    content_type=content_type or None, kind=kind)
        media.storage_key = storage.save(f"{self.user.org_id}/{media.id}/{filename}", raw)
        t = self.repo.add_transcript(project_id=project_id, title=filename, method=method,
                                     content="", source_media_id=media.id, source_filename=filename,
                                     language=language or None, transcription_status="pending")
        self.repo.commit()
        _tasks().transcribe_media.delay(t.id)
        self.repo.refresh(t)
        return TranscriptOut.model_validate(t)

    def _create_text(self, project_id: str, title: str, method: str, content: str,
                     source_filename: Optional[str] = None) -> TranscriptOut:
        self._project(project_id)
        if not content.strip():
            raise BusinessRuleViolationException("transcript_empty", "Empty or unreadable transcript")
        t = self.repo.add_transcript(project_id=project_id, title=title, method=method,
                                     content=content, source_filename=source_filename)
        self.repo.replace_segments(t, parse_dialogue(content))
        self.repo.commit()
        self.repo.refresh(t)
        return TranscriptOut.model_validate(t)

    def create_text(self, project_id: str, body: TranscriptIn) -> TranscriptOut:
        return self._create_text(project_id, body.title, body.method, body.content)

    def upload_text(self, project_id: str, filename: str, raw: bytes, method: str = "FGD") -> TranscriptOut:
        self._check_size(raw, MAX_TEXT_BYTES)
        return self._create_text(project_id, filename, method, _extract_text(filename, raw), filename)

    # --- read -------------------------------------------------------------------

    def list(self, project_id: str) -> list[TranscriptOut]:
        self._project(project_id)
        return [TranscriptOut.model_validate(t) for t in self.repo.list_for_project(project_id)]

    def get(self, transcript_id: str) -> TranscriptDetailOut:
        t = self._transcript(transcript_id)
        media = self.repo.get_media(t.source_media_id)
        return TranscriptDetailOut(
            **TranscriptOut.model_validate(t).model_dump(),
            content=t.content or "",
            source_filename=t.source_filename,
            segments=[SegmentOut.model_validate(s) for s in t.segments],
            speakers=summarize_speakers(t.segments, t.speaker_roles),
            media=MediaInfoOut(kind=media.kind, filename=media.filename,
                               content_type=media.content_type,
                               duration_sec=media.duration_sec) if media else None,
        )

    def media_file(self, transcript_id: str) -> MediaFile:
        t = self._transcript(transcript_id)
        media = self.repo.get_media(t.source_media_id)
        if not media or not media.storage_key:
            raise ResourceNotFoundException("Recording", transcript_id)
        path = storage.local_path(media.storage_key)
        if not os.path.exists(path):
            raise ResourceNotFoundException("Recording", transcript_id)
        fallback = "video/mp4" if media.kind == "video" else "audio/mpeg"
        return MediaFile(path=path, content_type=media.content_type or fallback,
                         filename=media.filename or os.path.basename(path))

    # --- edit --------------------------------------------------------------------

    def set_speaker_roles(self, transcript_id: str, body: SpeakerRolesIn) -> TranscriptDetailOut:
        """Mark speakers as researcher/participant (and give them display labels).
        Merges with existing settings; unknown speaker names are rejected."""
        t = self._transcript(transcript_id)
        known = {s.speaker for s in t.segments}
        unknown = sorted(set(body.roles) - known)
        if unknown:
            raise ValidationException(f"Unknown speaker(s): {', '.join(unknown)}",
                                      {"unknown": unknown})
        roles = dict(t.speaker_roles or {})
        for speaker, r in body.roles.items():
            roles[speaker] = {"role": r.role, "label": (r.label or "").strip() or None}
        t.speaker_roles = roles  # reassign so SQLAlchemy sees the JSON change
        self.repo.commit()
        return self.get(transcript_id)

    def retry_transcription(self, transcript_id: str) -> TranscriptOut:
        """Re-run ASR for a recording whose transcription failed."""
        t = self._transcript(transcript_id)
        if not t.source_media_id:
            raise BusinessRuleViolationException("retry_no_media", "Only recordings can be re-transcribed")
        if t.transcription_status not in ("error", "done"):
            raise BusinessRuleViolationException("retry_busy", "Transcription is still in progress")
        self.repo.replace_segments(t, [])
        t.content, t.transcription_status, t.transcription_error = "", "pending", ""
        self.repo.commit()
        _tasks().transcribe_media.delay(t.id)
        self.repo.refresh(t)
        return TranscriptOut.model_validate(t)

    def delete(self, transcript_id: str) -> dict:
        t = self._transcript(transcript_id)
        if self.repo.clip_count(t.id):
            raise BusinessRuleViolationException(
                "transcript_has_clips", "Delete this transcript's clips first")
        self.repo.delete(t)
        self.repo.commit()
        return {"deleted": transcript_id}
