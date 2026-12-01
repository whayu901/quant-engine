"""Clips — Model layer: tenant-scoped queries for clips, reels and the entities they point at."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from ... import models
from ...models_phase5 import Clip, Reel, ReelItem


class ClipRepository:
    def __init__(self, db: Session, org_id: str):
        self.db = db
        self.org_id = org_id

    def _owned(self, model, obj_id: Optional[str]):
        if not obj_id:
            return None
        obj = self.db.get(model, obj_id)
        return obj if obj and getattr(obj, "org_id", None) == self.org_id else None

    # --- parents -------------------------------------------------------------
    def get_project(self, project_id: str) -> Optional[models.Project]:
        return self._owned(models.Project, project_id)

    def get_transcript(self, transcript_id: str) -> Optional[models.Transcript]:
        return self._owned(models.Transcript, transcript_id)

    def get_media(self, media_id: Optional[str]) -> Optional[models.MediaAsset]:
        return self._owned(models.MediaAsset, media_id)

    def transcripts_by_id(self, project_id: str) -> dict[str, models.Transcript]:
        rows = (self.db.query(models.Transcript)
                .filter(models.Transcript.org_id == self.org_id,
                        models.Transcript.project_id == project_id).all())
        return {t.id: t for t in rows}

    # --- clips ----------------------------------------------------------------
    def get_clip(self, clip_id: str) -> Optional[Clip]:
        return self._owned(Clip, clip_id)

    def list_clips(self, project_id: str, transcript_id: Optional[str] = None) -> list[Clip]:
        q = self.db.query(Clip).filter(Clip.org_id == self.org_id, Clip.project_id == project_id)
        if transcript_id:
            q = q.filter(Clip.transcript_id == transcript_id)
        return q.order_by(Clip.created_at.desc(), Clip.id).all()

    def clips_in(self, project_id: str, clip_ids: list[str]) -> dict[str, Clip]:
        if not clip_ids:
            return {}
        rows = (self.db.query(Clip).filter(Clip.org_id == self.org_id, Clip.project_id == project_id,
                                           Clip.id.in_(set(clip_ids))).all())
        return {c.id: c for c in rows}

    def add_clip(self, **fields) -> Clip:
        c = Clip(org_id=self.org_id, **fields)
        self.db.add(c)
        self.db.flush()
        return c

    def add_media(self, **fields) -> models.MediaAsset:
        m = models.MediaAsset(org_id=self.org_id, **fields)
        self.db.add(m)
        self.db.flush()
        return m

    def delete_clip(self, clip: Clip) -> list[Reel]:
        """Delete a clip; returns the reels that lost an item (their render is now stale)."""
        reels = (self.db.query(Reel).join(ReelItem, ReelItem.reel_id == Reel.id)
                 .filter(ReelItem.clip_id == clip.id).all())
        self.db.delete(clip)
        return reels

    # --- reels ------------------------------------------------------------------
    def get_reel(self, reel_id: str) -> Optional[Reel]:
        return self._owned(Reel, reel_id)

    def list_reels(self, project_id: str) -> list[Reel]:
        return (self.db.query(Reel).filter(Reel.org_id == self.org_id, Reel.project_id == project_id)
                .order_by(Reel.created_at.desc(), Reel.id).all())

    def add_reel(self, **fields) -> Reel:
        r = Reel(org_id=self.org_id, **fields)
        self.db.add(r)
        self.db.flush()
        return r

    def set_reel_items(self, reel: Reel, clip_ids: list[str]) -> None:
        """Replace the reel's clips with `clip_ids` in order (positions 0..n-1)."""
        reel.items.clear()
        self.db.flush()   # free the (reel_id, position) slots before re-inserting
        for pos, cid in enumerate(clip_ids):
            reel.items.append(ReelItem(clip_id=cid, position=pos))
        self.db.flush()

    def delete_reel(self, reel: Reel) -> None:
        self.db.delete(reel)

    def commit(self) -> None:
        self.db.commit()

    def refresh(self, obj) -> None:
        self.db.refresh(obj)
