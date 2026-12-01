"""Concepts — ViewModel layer: qualitative concept tests.

Create/edit a study, start a run (Celery), and read results back with every citation resolved
to the verbatim transcript turn it points at.
"""

from __future__ import annotations

import re

from ... import models
from ...core.exceptions import BusinessRuleViolationException, ResourceNotFoundException
from ...models_phase4 import ConceptTest
from ..analysis.schemas import ParticipantOut, ProgressOut
from ..analysis.service import Citations
from .engine import DEFAULT_DIMENSIONS
from .repository import QUALITATIVE, ConceptRepository
from .schemas import (
    CellOut, ClaimOut, ConceptIn, ConceptOut, DimensionOut, InterviewOut, OverallOut, PreferenceOut,
    RatingOut, ResultsOut, ScorecardOut, StudyCreateIn, StudyDetailOut, StudySummaryOut,
    StudyUpdateIn, ThemeOut,
)


def _tasks():
    from ... import tasks  # lazy: app.tasks imports models at import time
    return tasks


def _concepts(items: list[ConceptIn]) -> list[dict]:
    return [{"id": f"c{i}", "label": c.label, "description": c.description, "aliases": c.aliases}
            for i, c in enumerate(items, start=1)]


def _dimensions(labels: list[str] | None) -> list[dict]:
    if labels is None:
        return [dict(d) for d in DEFAULT_DIMENSIONS]
    known = {d["label"].lower(): d["id"] for d in DEFAULT_DIMENSIONS}
    out, used = [], set()
    for i, label in enumerate(labels, start=1):
        did = known.get(label.lower()) or re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_") or f"d{i}"
        if did in used:
            did = f"{did}_{i}"
        used.add(did)
        out.append({"id": did, "label": label})
    return out


class ConceptService:
    def __init__(self, repo: ConceptRepository, user: models.User):
        self.repo = repo
        self.user = user

    # --- guards / mapping -----------------------------------------------------------

    def _project(self, project_id: str) -> models.Project:
        p = self.repo.get_project(project_id)
        if not p:
            raise ResourceNotFoundException("Project", project_id)
        return p

    def _study(self, study_id: str) -> ConceptTest:
        s = self.repo.get_study(study_id)
        if not s:
            raise ResourceNotFoundException("ConceptTest", study_id)
        return s

    def _ready_ids(self, project_id: str, requested: list[str] | None) -> list[str]:
        ready = {t.id for t in self.repo.ready_transcripts(project_id)}
        if requested is None:
            ids = [t.id for t in self.repo.ready_transcripts(project_id)]
        else:
            unknown = [i for i in requested if i not in ready]
            if unknown:
                raise BusinessRuleViolationException(
                    "concept_transcripts", "Some selected interviews are not ready (still transcribing, "
                    "empty, or from another project)", {"transcript_ids": unknown})
            ids = list(dict.fromkeys(requested))
        if not ids:
            raise BusinessRuleViolationException(
                "concept_no_transcripts", "This project has no ready interviews yet. Add one first.")
        return ids

    @staticmethod
    def _summary(s: ConceptTest) -> StudySummaryOut:
        cfg = s.qual_config or {}
        return StudySummaryOut(
            id=s.id, project_id=s.project_id, name=s.name, status=cfg.get("status", "pending"),
            error=cfg.get("error"), mode=cfg.get("mode"), model=cfg.get("model"),
            progress=ProgressOut(**(cfg.get("progress") or {})),
            concept_count=len(s.concepts or []), interview_count=len(cfg.get("transcript_ids", [])),
            created_at=s.created_at, run_at=cfg.get("run_at"))

    def _detail(self, s: ConceptTest) -> StudyDetailOut:
        ids = (s.qual_config or {}).get("transcript_ids", [])
        by_id = self.repo.transcripts_by_id(ids)
        return StudyDetailOut(
            **self._summary(s).model_dump(),
            concepts=[ConceptOut(**c) for c in (s.concepts or [])],
            dimensions=[DimensionOut(**d) for d in (s.metrics or [])],
            interviews=[InterviewOut(id=i, title=by_id[i].title) for i in ids if i in by_id],
            transcript_ids=ids)

    def _dispatch(self, s: ConceptTest) -> None:
        cfg = s.qual_config or {}
        s.qual_config = {**cfg, "status": "pending", "error": None,
                         "progress": {"done": 0, "total": len(cfg.get("transcript_ids", [])) + 1}}
        self.repo.commit()
        _tasks().run_concept_test.delay(s.id)
        self.repo.refresh(s)

    # --- studies ------------------------------------------------------------------------

    def create(self, project_id: str, body: StudyCreateIn) -> StudySummaryOut:
        self._project(project_id)
        ids = self._ready_ids(project_id, body.transcript_ids)
        s = ConceptTest(org_id=self.user.org_id, project_id=project_id, name=body.name.strip(),
                        test_type=QUALITATIVE, concepts=_concepts(body.concepts),
                        metrics=_dimensions(body.dimensions), status="draft", created_by=self.user.id,
                        qual_config={"status": "pending", "transcript_ids": ids})
        self.repo.add(s)
        self.repo.flush()
        self._dispatch(s)
        return self._summary(s)

    def list(self, project_id: str) -> list[StudySummaryOut]:
        self._project(project_id)
        return [self._summary(s) for s in self.repo.list_studies(project_id)]

    def get(self, study_id: str) -> StudyDetailOut:
        return self._detail(self._study(study_id))

    def update(self, study_id: str, body: StudyUpdateIn) -> StudyDetailOut:
        s = self._study(study_id)
        if (s.qual_config or {}).get("status") == "running":
            raise BusinessRuleViolationException("concept_busy", "Wait for the current run to finish")
        changed = False
        if body.name is not None:
            s.name = body.name.strip()
        if body.concepts is not None:
            new = _concepts(body.concepts)
            if new != (s.concepts or []):
                s.concepts, changed = new, True
        if body.dimensions is not None:
            new = _dimensions(body.dimensions)
            if new != (s.metrics or []):
                s.metrics, changed = new, True
        if body.transcript_ids is not None:
            ids = self._ready_ids(s.project_id, body.transcript_ids)
            if ids != (s.qual_config or {}).get("transcript_ids", []):
                s.qual_config = {**(s.qual_config or {}), "transcript_ids": ids}
                changed = True
        if changed:   # results no longer match the setup: clear, ask to run again
            s.qual_results = None
            s.qual_config = {**(s.qual_config or {}), "status": "pending", "error": None, "run_at": None,
                             "participants": [], "progress": {"done": 0, "total": 0}}
        self.repo.commit()
        self.repo.refresh(s)
        return self._detail(s)

    def run(self, study_id: str) -> StudySummaryOut:
        s = self._study(study_id)
        if (s.qual_config or {}).get("status") == "running":
            raise BusinessRuleViolationException("concept_busy", "This concept test is already running")
        self._dispatch(s)
        return self._summary(s)

    def delete(self, study_id: str) -> dict:
        s = self._study(study_id)
        self.repo.delete(s)
        self.repo.commit()
        return {"deleted": study_id}

    # --- results ------------------------------------------------------------------------------

    def results(self, study_id: str) -> ResultsOut:
        s = self._study(study_id)
        detail = self._detail(s)
        cfg, res = s.qual_config or {}, s.qual_results
        if not res:
            return ResultsOut(**detail.model_dump())

        cites = Citations(self.repo.transcripts_by_id(cfg.get("transcript_ids", [])))
        labels = {c["id"]: c["label"] for c in s.concepts or []}
        dim_labels = {d["id"]: d["label"] for d in s.metrics or []}

        def claim(c: dict) -> ClaimOut:
            return ClaimOut(text=c["text"], citations=cites.resolve(c.get("citations")))

        def cell(c: dict) -> CellOut:
            keys = list(dict.fromkeys([*c.get("citations", []),
                                       *(k for cl in (*c.get("likes", []), *c.get("dislikes", []))
                                         for k in cl.get("citations", []))]))
            return CellOut(participant_id=c["participant_id"], concept_id=c["concept_id"],
                           discussed=c["discussed"], summary=c.get("summary", ""), sentiment=c.get("sentiment"),
                           ratings=c.get("ratings") or {}, likes=[claim(x) for x in c.get("likes", [])],
                           dislikes=[claim(x) for x in c.get("dislikes", [])], citations=cites.resolve(keys))

        def theme(t: dict) -> ThemeOut:
            return ThemeOut(text=t["text"], count=t.get("count", 0), citations=cites.resolve(t.get("citations")))

        scorecards = [ScorecardOut(
            concept_id=c["concept_id"], label=labels.get(c["concept_id"], c["concept_id"]),
            summary=c.get("summary", ""), discussed=c["discussed"], total=c["total"],
            sentiment_counts=c["sentiment_counts"], sentiment_n=c["sentiment_n"],
            sentiment_pct=c["sentiment_pct"],
            ratings=[RatingOut(dimension_id=d, label=dim_labels.get(d, d), avg=v["avg"], n=v["n"])
                     for d, v in (c.get("ratings") or {}).items()],
            top_likes=[theme(t) for t in c.get("top_likes", [])],
            top_dislikes=[theme(t) for t in c.get("top_dislikes", [])]) for c in res.get("concepts", [])]

        o = res.get("overall") or {}
        pref_id = o.get("preferred_concept_id")
        overall = OverallOut(
            preferred_concept_id=pref_id, preferred_label=labels.get(pref_id) if pref_id else None,
            summary=o.get("summary", ""), reasons=[claim(r) for r in o.get("reasons", [])],
            preferences=[PreferenceOut(participant_id=p["participant_id"], concept_id=p["concept_id"],
                                       concept_label=labels.get(p["concept_id"], p["concept_id"]),
                                       reason=p.get("reason", ""), citations=cites.resolve(p.get("citations")))
                         for p in res.get("preferences", [])])
        participants = [ParticipantOut(id=r["id"], transcript_id=r["transcript_id"],
                                       transcript_title=cites.title(r["transcript_id"]), speaker=r["speaker"],
                                       label=cites.label(r["transcript_id"], r["speaker"]))
                        for r in cfg.get("participants", [])]
        return ResultsOut(**detail.model_dump(), participants=participants, scorecards=scorecards,
                          overall=overall, cells=[cell(c) for c in res.get("cells", [])])
