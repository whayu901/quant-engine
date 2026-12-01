"""Masked client deliverables (UU PDP): the same placeholders the transcript's Masked view shows.

Reuses `transcripts.pii` (no new detectors). One `PiiContext` per interview, built exactly like the
Masked view builds it (speaker names/labels + project terms, honorific names learned from every turn),
so `[NAMA_1]` / `[TELEPON]` / "Moderator" / "Participant 1" match what the researcher already reviewed.
Shared by the Word/PowerPoint exports (analysis) and the highlight reels (clips).
"""

from __future__ import annotations

from typing import Iterable, Optional

from ..transcripts.pii import PiiContext, mask_text, project_terms_for
from .schemas import (
    CellOut, CitationOut, GridDetailOut, KeyPointOut, ParticipantOut, QuestionReportOut, ReportOut,
)

MASKED_NOTE = "Personal data masked (UU PDP)"
MASKED_SUFFIX = "-masked"


class DeliverableMasker:
    def __init__(self, transcripts: Iterable, terms: Optional[list[str]] = None):
        self._ctx: dict[str, PiiContext] = {}
        for t in transcripts:
            ctx = PiiContext.from_transcript(t, terms if terms is not None else project_terms_for(t))
            for seg in t.segments:           # learn "Bu Sari" anywhere in the interview first -> stable numbering
                ctx.discover(seg.text or "")
            self._ctx[t.id] = ctx

    # -- primitives --

    def text(self, transcript_id: str, s: str) -> str:
        ctx = self._ctx.get(transcript_id)
        return mask_text(s or "", ctx).text if ctx else self._free(s, list(self._ctx))

    def _free(self, s: str, transcript_ids: list[str]) -> str:
        """Text not tied to one interview (synthesis, key points): every cited interview's context in turn."""
        out = s or ""
        for tid in transcript_ids:
            ctx = self._ctx.get(tid)
            if ctx:
                out = mask_text(out, ctx).text
        return out

    def speaker(self, transcript_id: str, raw: str) -> str:
        ctx = self._ctx.get(transcript_id)
        return (ctx.speaker_labels.get(raw) if ctx else None) or "Participant"

    def cite(self, c: CitationOut) -> CitationOut:
        label = self.speaker(c.transcript_id, c.speaker)
        return c.model_copy(update={
            "text": self.text(c.transcript_id, c.text), "speaker": label, "speaker_label": label,
            "transcript_title": self.text(c.transcript_id, c.transcript_title)})

    # -- structures --

    def report(self, rep: ReportOut) -> ReportOut:
        all_ids = list(self._ctx)
        qs = []
        for q in rep.questions:
            points = []
            for p in q.points:
                ids = list(dict.fromkeys(c.transcript_id for c in p.citations)) or all_ids
                points.append(KeyPointOut(text=self._free(p.text, ids),
                                          citations=[self.cite(c) for c in p.citations]))
            qs.append(QuestionReportOut(**{**q.model_dump(), "summary": self._free(q.summary, all_ids),
                                           "points": points}))
        return rep.model_copy(update={"questions": qs})

    def grid(self, grid: GridDetailOut) -> GridDetailOut:
        by_pid = {p.id: p for p in grid.participants}
        parts = [ParticipantOut(**{**p.model_dump(), "speaker": self.speaker(p.transcript_id, p.speaker),
                                   "label": self.speaker(p.transcript_id, p.speaker),
                                   "transcript_title": self.text(p.transcript_id, p.transcript_title)})
                 for p in grid.participants]
        cells = []
        for c in grid.cells:
            tid = by_pid[c.participant_id].transcript_id if c.participant_id in by_pid else None
            cells.append(CellOut(**{**c.model_dump(),
                                    "summary": self.text(tid, c.summary) if tid else self._free(c.summary, list(self._ctx)),
                                    "citations": [self.cite(x) for x in c.citations]}))
        return grid.model_copy(update={"participants": parts, "cells": cells})
