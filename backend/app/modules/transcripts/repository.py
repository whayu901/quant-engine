"""Transcripts — Model layer: tenant-scoped persistence for transcripts, segments, media."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from ... import models
from .models import ProjectPiiTerms, TranscriptTranslation


class TranscriptRepository:
    def __init__(self, db: Session, org_id: str):
        self.db = db
        self.org_id = org_id

    def _owned(self, model, obj_id: str):
        obj = self.db.get(model, obj_id)
        return obj if obj and getattr(obj, "org_id", None) == self.org_id else None

    def get_project(self, project_id: str) -> Optional[models.Project]:
        return self._owned(models.Project, project_id)

    def get(self, transcript_id: str) -> Optional[models.Transcript]:
        return self._owned(models.Transcript, transcript_id)

    def get_media(self, media_id: Optional[str]) -> Optional[models.MediaAsset]:
        return self._owned(models.MediaAsset, media_id) if media_id else None

    def list_for_project(self, project_id: str) -> list[models.Transcript]:
        return (self.db.query(models.Transcript)
                .filter(models.Transcript.org_id == self.org_id,
                        models.Transcript.project_id == project_id)
                .order_by(models.Transcript.created_at.desc())
                .all())

    def add_media(self, **fields) -> models.MediaAsset:
        media = models.MediaAsset(org_id=self.org_id, **fields)
        self.db.add(media)
        self.db.flush()
        return media

    def add_transcript(self, **fields) -> models.Transcript:
        t = models.Transcript(org_id=self.org_id, **fields)
        self.db.add(t)
        self.db.flush()
        return t

    def replace_segments(self, transcript: models.Transcript, segments: list[dict]) -> None:
        transcript.segments.clear()
        for i, seg in enumerate(segments):
            transcript.segments.append(models.TranscriptSegment(
                idx=i, speaker=seg.get("speaker"), start_sec=seg.get("start"),
                end_sec=seg.get("end"), text=seg.get("text")))

    def clip_count(self, transcript_id: str) -> int:
        from ...models_phase5 import Clip
        return self.db.query(Clip).filter(Clip.transcript_id == transcript_id).count()

    def delete(self, transcript: models.Transcript) -> None:
        self.db.query(TranscriptTranslation).filter(
            TranscriptTranslation.transcript_id == transcript.id).delete(synchronize_session=False)
        self.db.delete(transcript)

    # --- privacy + translation ------------------------------------------------

    def get_pii_terms(self, project_id: str) -> list[str]:
        row = self.db.get(ProjectPiiTerms, project_id)
        return list(row.terms or []) if row and row.org_id == self.org_id else []

    def set_pii_terms(self, project_id: str, terms: list[str]) -> None:
        row = self.db.get(ProjectPiiTerms, project_id)
        if row is None:
            self.db.add(ProjectPiiTerms(project_id=project_id, org_id=self.org_id, terms=terms))
        else:
            row.terms = terms

    def get_translation(self, transcript_id: str, language: str) -> Optional[TranscriptTranslation]:
        return (self.db.query(TranscriptTranslation)
                .filter(TranscriptTranslation.org_id == self.org_id,
                        TranscriptTranslation.transcript_id == transcript_id,
                        TranscriptTranslation.language == language).first())

    def list_translations(self, transcript_id: str) -> list[TranscriptTranslation]:
        return (self.db.query(TranscriptTranslation)
                .filter(TranscriptTranslation.org_id == self.org_id,
                        TranscriptTranslation.transcript_id == transcript_id)
                .order_by(TranscriptTranslation.language).all())

    def reset_translation(self, transcript_id: str, language: str) -> TranscriptTranslation:
        """Create the row, or wipe the existing one, ready for a (re)run."""
        row = self.get_translation(transcript_id, language)
        if row is None:
            row = TranscriptTranslation(org_id=self.org_id, transcript_id=transcript_id, language=language)
            self.db.add(row)
        row.status, row.segments, row.error = "pending", [], ""
        row.mode = row.model = None
        row.masked, row.progress_done, row.progress_total, row.tokens = False, 0, 0, 0
        self.db.flush()
        return row

    def commit(self) -> None:
        self.db.commit()

    def refresh(self, obj) -> None:
        self.db.refresh(obj)
