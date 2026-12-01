"""Clips — reel rendering job body (called by the `render_reel` Celery task in app/tasks.py)."""

from __future__ import annotations

import os
import tempfile
from datetime import datetime

from sqlalchemy.orm import Session

from ... import models
from ...models_phase5 import Reel
from ...storage import storage
from ..analysis.masking import DeliverableMasker
from . import media as ffmpeg


def _segments(db: Session, reel: Reel) -> list[ffmpeg.ReelSegment]:
    masker = None
    if reel.mask_pii:   # UU PDP: cards + captions use the transcript Masked-view placeholders
        ts = {c.transcript_id: db.get(models.Transcript, c.transcript_id) for c in (i.clip for i in reel.items)}
        masker = DeliverableMasker([t for t in ts.values() if t])
    out = []
    for item in sorted(reel.items, key=lambda i: i.position):
        clip = item.clip
        t = db.get(models.Transcript, clip.transcript_id)
        roles = (t.speaker_roles or {}) if t else {}
        names = [((roles.get(s) or {}).get("label") or s) for s in (clip.speakers or [])]
        title = t.title if t else ""
        quote = clip.quote_text or clip.name
        if masker:
            names = [masker.speaker(clip.transcript_id, s) for s in (clip.speakers or [])]
            title = masker.text(clip.transcript_id, title)
            quote = masker.text(clip.transcript_id, quote)
        caption = " · ".join(p for p in (", ".join(names), title) if p)
        src, kind = None, None
        if clip.source_media_id:
            media = db.get(models.MediaAsset, clip.source_media_id)
            path = storage.local_path(media.storage_key) if media and media.storage_key else None
            if not path or not os.path.exists(path):
                raise ffmpeg.MediaError(f'The recording for clip "{clip.name}" is missing')
            src, kind = path, media.kind
        out.append(ffmpeg.ReelSegment(src=src, kind=kind, start=clip.start_time or 0, end=clip.end_time or 0,
                                      quote=quote, caption=caption))
    return out


def run_reel_render(db: Session, reel_id: str) -> None:
    """Render the reel to MP4, store it, and record status / readable error on the reel."""
    reel = db.get(Reel, reel_id)
    if not reel:
        return
    reel.status, reel.error_message = "processing", None
    db.commit()
    try:
        segments = _segments(db, reel)
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "reel.mp4")
            total = ffmpeg.render_reel(segments, reel.name, out, tmp)
            with open(out, "rb") as fh:
                key = storage.save(f"reels/{reel.org_id}/{reel.id}.mp4", fh.read())
        asset = models.MediaAsset(org_id=reel.org_id, project_id=reel.project_id, filename=f"{reel.name}.mp4",
                                  content_type="video/mp4", kind="video", storage_key=key, duration_sec=total)
        db.add(asset)
        db.flush()
        reel.reel_media_id, reel.total_duration = asset.id, total
        reel.status, reel.error_message = "ready", None
    except Exception as e:  # noqa - the user sees this text
        db.rollback()
        reel = db.get(Reel, reel_id)
        reel.status, reel.error_message = "failed", (str(e) or e.__class__.__name__)[:1000]
        reel.reel_media_id = None
    reel.updated_at = datetime.utcnow()
    db.commit()
