"""Run a qualitative concept test end to end (called from the Celery task `run_concept_test`).

One analyst call per interview (all concepts at once), then one synthesis call. Progress and
errors are written to study.qual_config so the UI can poll; failures never raise.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Optional

from ...core.llm_providers import friendly_llm_error
from ...models_phase4 import ConceptTest
from ..analysis.runner import build_docs
from .engine import Concept, ConceptAnalyst, aggregate
from .repository import ConceptRepository


def _set_state(study: ConceptTest, **changes) -> None:
    study.qual_config = {**(study.qual_config or {}), **changes}   # reassign so the JSON change is saved


def concepts_of(study: ConceptTest) -> list[Concept]:
    return [Concept(c["id"], c["label"], c.get("description") or "", tuple(c.get("aliases") or ()))
            for c in (study.concepts or [])]


def run_study(repo: ConceptRepository, study_id: str, analyst: ConceptAnalyst) -> None:
    study: Optional[ConceptTest] = repo.get_study(study_id)
    if not study:
        return
    try:
        cfg = study.qual_config or {}
        concepts = concepts_of(study)
        dimensions = list(study.metrics or [])
        ids = cfg.get("transcript_ids", [])
        by_id = repo.transcripts_by_id(ids)
        docs = build_docs([by_id[i] for i in ids if i in by_id])

        study.qual_results = None
        _set_state(study, status="running", error=None, mode=analyst.mode, model=analyst.model,
                   progress={"done": 0, "total": len(docs) + 1},
                   participants=[{"id": p.id, "transcript_id": p.transcript_id, "speaker": p.speaker}
                                 for d in docs for p in d.participants])
        study.status = "active"
        repo.commit()

        cells, prefs = [], []
        for i, doc in enumerate(docs, start=1):
            res = analyst.analyze_interview(doc, concepts, dimensions)
            cells.extend(res.cells)
            prefs.extend(res.preferences)
            _set_state(study, progress={"done": i, "total": len(docs) + 1})
            repo.commit()

        turns = {t.key: t for d in docs for t in d.turns}
        participants = {p.id: p for d in docs for p in d.participants}
        syn = analyst.synthesize(concepts, dimensions, cells, prefs, turns, participants)
        agg = aggregate(concepts, dimensions, cells)
        by_c = {s.concept_id: s for s in syn.concepts}

        study.qual_results = {
            "cells": [asdict(c) for c in cells],
            "preferences": [asdict(p) for p in prefs],
            "concepts": [{"concept_id": c.id, **agg[c.id],
                          "summary": by_c[c.id].summary if c.id in by_c else "",
                          "top_likes": [asdict(t) for t in by_c[c.id].top_likes] if c.id in by_c else [],
                          "top_dislikes": [asdict(t) for t in by_c[c.id].top_dislikes] if c.id in by_c else []}
                         for c in concepts],
            "overall": asdict(syn.overall),
        }
        study.status = "completed"
        _set_state(study, status="done", progress={"done": len(docs) + 1, "total": len(docs) + 1},
                   run_at=datetime.utcnow().isoformat())
        repo.commit()
    except Exception as exc:  # noqa: BLE001 — any failure becomes a visible study error
        repo.rollback()
        study = repo.get_study(study_id)
        if study:
            _set_state(study, status="error", error=friendly_llm_error(exc))
            repo.commit()
