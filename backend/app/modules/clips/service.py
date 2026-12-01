"""Clips — ViewModel layer.

Cut clips from a transcript's turns (or seconds), serve the clip's media (cut on demand with
ffmpeg and cached in storage), and manage highlight reels (ordered clips, async MP4 render).
"""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from ... import models
from ...core.exceptions import (
    BusinessRuleViolationException, ExternalServiceException, InvalidStateException,
    ResourceNotFoundException, ValidationException,
)
from ...models_phase5 import Clip, Reel
from ...storage import storage
from . import media as ffmpeg
from .repository import ClipRepository
from .schemas import (
    ClipCreateIn, ClipOut, ClipUpdateIn, ReelCreateIn, ReelDetailOut, ReelItemOut, ReelSummaryOut,
    ReelUpdateIn,
)
from ..analysis.masking import MASKED_SUFFIX

PAD_SEC = 0.5
MAX_CLIP_SEC = 600
STALE_RENDER = timedelta(minutes=30)   # a render stuck "processing" this long may be restarted


@dataclass
class MediaFile:
    path: str
    content_type: str
    filename: str


def _tasks():
    from ... import tasks  # lazy: app.tasks imports models at import time
    return tasks


def _clean_tags(tags: list[str]) -> list[str]:
    seen: list[str] = []
    for t in tags or []:
        t = " ".join(str(t).split())[:40]
        if t and t.lower() not in {s.lower() for s in seen}:
            seen.append(t)
    return seen


def _default_title(quote: str) -> str:
    words = quote.split()
    title = " ".join(words[:8])
    if len(words) > 8 or len(title) > 60:
        title = title[:60].rstrip(" ,.;:") + "…"
    return title or "Clip"


def _safe_filename(name: str, ext: str) -> str:
    base = re.sub(r"[^\w\- ]+", "", name, flags=re.UNICODE).strip().replace(" ", "_")[:80] or "download"
    return f"{base}.{ext}"


class ClipService:
    def __init__(self, repo: ClipRepository, user: models.User):
        self.repo = repo
        self.user = user

    # --- guards -----------------------------------------------------------------

    def _project(self, project_id: str) -> models.Project:
        p = self.repo.get_project(project_id)
        if not p:
            raise ResourceNotFoundException("Project", project_id)
        return p

    def _transcript(self, transcript_id: str) -> models.Transcript:
        t = self.repo.get_transcript(transcript_id)
        if not t:
            raise ResourceNotFoundException("Transcript", transcript_id)
        return t

    def _clip(self, clip_id: str) -> Clip:
        c = self.repo.get_clip(clip_id)
        if not c:
            raise ResourceNotFoundException("Clip", clip_id)
        return c

    def _reel(self, reel_id: str) -> Reel:
        r = self.repo.get_reel(reel_id)
        if not r:
            raise ResourceNotFoundException("Reel", reel_id)
        return r

    # --- mapping ------------------------------------------------------------------

    def _clip_out(self, c: Clip, transcripts: dict[str, models.Transcript]) -> ClipOut:
        t = transcripts.get(c.transcript_id)
        roles = (t.speaker_roles or {}) if t else {}
        speakers = list(c.speakers or [])
        labels = [((roles.get(s) or {}).get("label") or s) for s in speakers]
        media = self.repo.get_media(c.source_media_id)
        return ClipOut(
            id=c.id, project_id=c.project_id, transcript_id=c.transcript_id,
            transcript_title=t.title if t else "Deleted interview",
            title=c.name, note=c.description, tags=list(c.tags or []),
            quote_text=c.quote_text or "", speakers=speakers, speaker_labels=labels,
            start_idx=c.start_idx, end_idx=c.end_idx,
            start_sec=c.start_time or 0, end_sec=c.end_time or 0, duration_sec=c.duration or 0,
            has_media=bool(c.source_media_id), media_kind=media.kind if media else None,
            created_at=c.created_at)

    def _clips_out(self, clips: list[Clip], project_id: str) -> list[ClipOut]:
        transcripts = self.repo.transcripts_by_id(project_id)
        return [self._clip_out(c, transcripts) for c in clips]

    # --- create -----------------------------------------------------------------------

    def create(self, transcript_id: str, body: ClipCreateIn) -> ClipOut:
        t = self._transcript(transcript_id)
        segs = list(t.segments)
        source = self.repo.get_media(t.source_media_id)
        timed = bool(source and source.storage_key)

        if body.start_idx is not None:
            lo, hi = body.start_idx, body.end_idx
            if hi < lo:
                raise ValidationException("end_idx must be >= start_idx")
            chosen = [s for s in segs if lo <= s.idx <= hi]
            if len(chosen) != hi - lo + 1:
                raise ValidationException("Turn range is outside this transcript",
                                          {"start_idx": lo, "end_idx": hi})
            pad = PAD_SEC
            times = [s for s in chosen if s.start_sec is not None]
            if timed and len(times) == len(chosen):
                start = chosen[0].start_sec
                last = chosen[-1]
                end = last.end_sec
                if end is None:
                    nxt = next((s.start_sec for s in segs if s.idx > last.idx and s.start_sec is not None), None)
                    end = nxt if nxt is not None else last.start_sec + 10
                start, end = max(start - pad, 0.0), end + pad
            else:
                start = end = None   # text-only quote clip
        else:
            if not timed:
                raise BusinessRuleViolationException(
                    "clip_no_media", "This transcript has no recording; select turns to save a quote clip")
            start, end = body.start_sec, body.end_sec
            chosen = [s for s in segs if s.start_sec is not None and s.start_sec < end
                      and (s.end_sec if s.end_sec is not None else s.start_sec) > start]
            if end <= start:
                raise ValidationException("end_sec must be greater than start_sec")

        if start is not None:
            if source.duration_sec:
                end = min(end, source.duration_sec)
                if start >= end:
                    raise ValidationException("The clip starts after the end of the recording")
            if end - start > MAX_CLIP_SEC:
                raise ValidationException(f"A clip can be at most {MAX_CLIP_SEC // 60} minutes long")

        quote = "\n".join((s.text or "").strip() for s in chosen if (s.text or "").strip())
        speakers: list[str] = []
        for s in chosen:
            if s.speaker and s.speaker not in speakers:
                speakers.append(s.speaker)
        has_media = start is not None
        clip = self.repo.add_clip(
            project_id=t.project_id, transcript_id=t.id,
            name=(body.title or "").strip() or _default_title(quote),
            description=(body.note or "").strip() or None, tags=_clean_tags(body.tags),
            quote_text=quote, speakers=speakers, segment_ids=[s.id for s in chosen],
            start_idx=chosen[0].idx if chosen else None, end_idx=chosen[-1].idx if chosen else None,
            start_time=start if has_media else 0.0, end_time=end if has_media else 0.0,
            duration=(end - start) if has_media else ffmpeg.quote_seconds(quote),
            source_media_id=source.id if has_media else None,
            status="pending" if has_media else "ready", created_by=self.user.id)
        self.repo.commit()
        self.repo.refresh(clip)
        return self._clip_out(clip, {t.id: t})

    # --- read / edit ----------------------------------------------------------------------

    def list(self, project_id: str, transcript_id: Optional[str] = None, tag: Optional[str] = None,
             speaker: Optional[str] = None) -> list[ClipOut]:
        self._project(project_id)
        out = self._clips_out(self.repo.list_clips(project_id, transcript_id), project_id)
        if tag:
            out = [c for c in out if tag.lower() in {x.lower() for x in c.tags}]
        if speaker:
            sp = speaker.lower()
            out = [c for c in out if sp in {x.lower() for x in c.speakers + c.speaker_labels}]
        return out

    def get(self, clip_id: str) -> ClipOut:
        c = self._clip(clip_id)
        return self._clips_out([c], c.project_id)[0]

    def update(self, clip_id: str, body: ClipUpdateIn) -> ClipOut:
        c = self._clip(clip_id)
        if body.title is not None:
            if not body.title.strip():
                raise ValidationException("Title cannot be empty")
            c.name = body.title.strip()
        if body.note is not None:
            c.description = body.note.strip() or None
        if body.tags is not None:
            c.tags = _clean_tags(body.tags)
        self.repo.commit()
        return self.get(clip_id)

    def delete(self, clip_id: str) -> dict:
        c = self._clip(clip_id)
        for reel in self.repo.delete_clip(c):
            self._invalidate_render(reel)
        self.repo.commit()
        return {"deleted": clip_id}

    # --- media ------------------------------------------------------------------------------

    def media_file(self, clip_id: str) -> MediaFile:
        """The clip's own media file, cut from the recording on first request and cached."""
        c = self._clip(clip_id)
        if not c.source_media_id:
            raise ResourceNotFoundException("Clip media", clip_id)
        cached = self.repo.get_media(c.clip_media_id)
        if cached and cached.storage_key and os.path.exists(storage.local_path(cached.storage_key)):
            return self._media_file(c, cached)

        source = self.repo.get_media(c.source_media_id)
        if not source or not source.storage_key or not os.path.exists(storage.local_path(source.storage_key)):
            raise ResourceNotFoundException("Recording", c.transcript_id)
        video = source.kind == "video"
        ext, ctype = ("mp4", "video/mp4") if video else ("m4a", "audio/mp4")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out = os.path.join(tmp, f"clip.{ext}")
                ffmpeg.cut_clip(storage.local_path(source.storage_key), out, c.start_time, c.end_time,
                                "video" if video else "audio")
                with open(out, "rb") as fh:
                    key = storage.save(f"clips/{c.org_id}/{c.id}.{ext}", fh.read())
        except ffmpeg.MediaError as e:
            c.status, c.error_message = "failed", str(e)[:1000]
            self.repo.commit()
            raise ExternalServiceException("ffmpeg", str(e))
        asset = self.repo.add_media(project_id=c.project_id, filename=_safe_filename(c.name, ext),
                                    content_type=ctype, kind="video" if video else "audio",
                                    storage_key=key, duration_sec=c.duration)
        c.clip_media_id, c.status, c.error_message = asset.id, "ready", None
        self.repo.commit()
        return self._media_file(c, asset)

    @staticmethod
    def _media_file(c: Clip, asset: models.MediaAsset) -> MediaFile:
        return MediaFile(path=storage.local_path(asset.storage_key), content_type=asset.content_type or "video/mp4",
                         filename=asset.filename or f"{c.id}.mp4")

    # --- reels ----------------------------------------------------------------------------------

    def _reel_summary(self, r: Reel, clips: Optional[list[Clip]] = None) -> dict:
        clips = clips if clips is not None else [i.clip for i in r.items]
        return dict(id=r.id, project_id=r.project_id, title=r.name, status=r.status or "draft",
                    error=r.error_message, clip_count=len(clips),
                    duration_sec=round(sum(c.duration or 0 for c in clips), 2),
                    download_ready=r.status == "ready" and bool(r.reel_media_id),
                    mask_pii=bool(r.mask_pii),
                    created_at=r.created_at, updated_at=r.updated_at)

    def _reel_detail(self, r: Reel) -> ReelDetailOut:
        transcripts = self.repo.transcripts_by_id(r.project_id)
        items = sorted(r.items, key=lambda i: i.position)
        return ReelDetailOut(
            **self._reel_summary(r, [i.clip for i in items]),
            items=[ReelItemOut(position=n, clip=self._clip_out(i.clip, transcripts))
                   for n, i in enumerate(items)])

    def _valid_clip_ids(self, project_id: str, clip_ids: list[str]) -> list[str]:
        found = self.repo.clips_in(project_id, clip_ids)
        missing = [c for c in dict.fromkeys(clip_ids) if c not in found]
        if missing:
            raise ResourceNotFoundException("Clip", ", ".join(missing))
        return list(clip_ids)

    @staticmethod
    def _invalidate_render(reel: Reel) -> None:
        if reel.status in ("ready", "failed"):
            reel.status, reel.reel_media_id, reel.error_message, reel.total_duration = "draft", None, None, None

    def create_reel(self, project_id: str, body: ReelCreateIn) -> ReelDetailOut:
        self._project(project_id)
        ids = self._valid_clip_ids(project_id, body.clip_ids)
        reel = self.repo.add_reel(project_id=project_id, name=body.title.strip(), status="draft",
                                  purpose="highlight", created_by=self.user.id)
        self.repo.set_reel_items(reel, ids)
        self.repo.commit()
        self.repo.refresh(reel)
        return self._reel_detail(reel)

    def list_reels(self, project_id: str) -> list[ReelSummaryOut]:
        self._project(project_id)
        return [ReelSummaryOut(**self._reel_summary(r)) for r in self.repo.list_reels(project_id)]

    def get_reel(self, reel_id: str) -> ReelDetailOut:
        return self._reel_detail(self._reel(reel_id))

    def update_reel(self, reel_id: str, body: ReelUpdateIn) -> ReelDetailOut:
        r = self._reel(reel_id)
        if r.status == "processing" and not self._stale(r):
            raise InvalidStateException("Reel", "processing", "edit")
        if body.title is not None:
            if not body.title.strip():
                raise ValidationException("Title cannot be empty")
            r.name = body.title.strip()
        if body.clip_ids is not None:
            before = [i.clip_id for i in sorted(r.items, key=lambda i: i.position)]
            ids = self._valid_clip_ids(r.project_id, body.clip_ids)
            if ids != before:
                self.repo.set_reel_items(r, ids)
                self._invalidate_render(r)
        self.repo.commit()
        self.repo.refresh(r)
        return self._reel_detail(r)

    def delete_reel(self, reel_id: str) -> dict:
        r = self._reel(reel_id)
        self.repo.delete_reel(r)
        self.repo.commit()
        return {"deleted": reel_id}

    @staticmethod
    def _stale(r: Reel) -> bool:
        return bool(r.updated_at and datetime.utcnow() - r.updated_at > STALE_RENDER)

    def render(self, reel_id: str, mask_pii: bool = False) -> ReelDetailOut:
        r = self._reel(reel_id)
        if not r.items:
            raise BusinessRuleViolationException("reel_empty", "Add at least one clip before rendering")
        if r.status == "processing" and not self._stale(r):
            raise InvalidStateException("Reel", "processing", "render")
        r.status, r.error_message, r.reel_media_id = "processing", None, None
        r.mask_pii = bool(mask_pii)
        r.updated_at = datetime.utcnow()
        self.repo.commit()
        _tasks().render_reel.delay(r.id)
        self.repo.refresh(r)
        return self._reel_detail(r)

    def download_file(self, reel_id: str) -> MediaFile:
        r = self._reel(reel_id)
        asset = self.repo.get_media(r.reel_media_id)
        if r.status != "ready" or not asset or not asset.storage_key:
            raise InvalidStateException("Reel", r.status or "draft", "download")
        path = storage.local_path(asset.storage_key)
        if not os.path.exists(path):
            raise ResourceNotFoundException("Rendered reel", reel_id)
        return MediaFile(path=path, content_type="video/mp4", filename=_safe_filename(r.name + (MASKED_SUFFIX if r.mask_pii else ""), "mp4"))
