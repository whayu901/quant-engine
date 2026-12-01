"""Analysis — ViewModel layer: analysis grids (1c) and content analysis reports (1d).

Creating/editing a grid, starting a run (Celery), and reading results back with every
citation resolved to the verbatim transcript turn it points at.
"""

from __future__ import annotations

import io
import re
from datetime import datetime

from ... import models
from ...core.exceptions import BusinessRuleViolationException, ResourceNotFoundException
from ...models_phase2 import AnalysisGrid
from .masking import MASKED_NOTE, MASKED_SUFFIX, DeliverableMasker
from .repository import AnalysisRepository
from .schemas import (
    CellOut, CitationOut, CoverageOut, GridCreateIn, GridDetailOut, GridSummaryOut, GridUpdateIn,
    KeyPointOut, ParticipantOut, ProgressOut, QuestionOut, QuestionReportOut, ReportOut,
)


def _tasks():
    from ... import tasks  # lazy: app.tasks imports models at import time
    return tasks


def _questions(texts: list[str]) -> list[dict]:
    return [{"id": f"q{i}", "text": t} for i, t in enumerate(texts, start=1)]


class Citations:
    """Resolves "transcript_id:idx" keys to verbatim turns (+ current speaker labels)."""

    def __init__(self, transcripts: dict[str, models.Transcript]):
        self._turns: dict[str, CitationOut] = {}
        self._labels: dict[tuple[str, str], str] = {}
        for t in transcripts.values():
            roles = t.speaker_roles or {}
            for spk, r in roles.items():
                if (r or {}).get("label"):
                    self._labels[(t.id, spk)] = r["label"]
            for s in t.segments:
                spk = s.speaker or "Unknown"
                self._turns[f"{t.id}:{s.idx}"] = CitationOut(
                    transcript_id=t.id, transcript_title=t.title, segment_idx=s.idx, speaker=spk,
                    speaker_label=self._labels.get((t.id, spk), spk), text=s.text or "",
                    start_sec=s.start_sec)
        self._titles = {t.id: t.title for t in transcripts.values()}

    def resolve(self, keys: list[str]) -> list[CitationOut]:
        # Turns deleted since the run simply drop out.
        return [self._turns[k] for k in keys or [] if k in self._turns]

    def label(self, transcript_id: str, speaker: str) -> str:
        return self._labels.get((transcript_id, speaker), speaker)

    def title(self, transcript_id: str) -> str:
        return self._titles.get(transcript_id, "Deleted interview")


class AnalysisService:
    def __init__(self, repo: AnalysisRepository, user: models.User):
        self.repo = repo
        self.user = user

    # --- guards / mapping -----------------------------------------------------------

    def _project(self, project_id: str) -> models.Project:
        p = self.repo.get_project(project_id)
        if not p:
            raise ResourceNotFoundException("Project", project_id)
        return p

    def _grid(self, grid_id: str) -> AnalysisGrid:
        g = self.repo.get_grid(grid_id)
        if not g:
            raise ResourceNotFoundException("AnalysisGrid", grid_id)
        return g

    @staticmethod
    def _summary(g: AnalysisGrid) -> GridSummaryOut:
        cfg = g.config or {}
        return GridSummaryOut(
            id=g.id, project_id=g.project_id, name=g.name, status=cfg.get("status", "pending"),
            error=cfg.get("error"), mode=cfg.get("mode"), model=cfg.get("model"),
            progress=ProgressOut(**(cfg.get("progress") or {})),
            question_count=len(g.columns or []), interview_count=len(cfg.get("transcript_ids", [])),
            created_at=g.created_at, run_at=cfg.get("run_at"))

    def _dispatch(self, g: AnalysisGrid) -> None:
        g.config = {**(g.config or {}), "status": "pending", "error": None,
                    "progress": {"done": 0, "total": len((g.config or {}).get("transcript_ids", [])) + 1}}
        self.repo.commit()
        _tasks().run_analysis_grid.delay(g.id)
        self.repo.refresh(g)

    # --- grids ------------------------------------------------------------------------

    def create(self, project_id: str, body: GridCreateIn) -> GridSummaryOut:
        self._project(project_id)
        ready = {t.id: t for t in self.repo.ready_transcripts(project_id)}
        if body.transcript_ids is None:
            ids = list(ready)
        else:
            unknown = [i for i in body.transcript_ids if i not in ready]
            if unknown:
                raise BusinessRuleViolationException(
                    "grid_transcripts", "Some selected interviews are not ready (still transcribing, "
                    "empty, or from another project)", {"transcript_ids": unknown})
            ids = list(dict.fromkeys(body.transcript_ids))
        if not ids:
            raise BusinessRuleViolationException(
                "grid_no_transcripts", "This project has no ready interviews yet. Add one first.")

        g = AnalysisGrid(org_id=self.user.org_id, project_id=project_id, name=body.name.strip(),
                         columns=_questions(body.questions), rows=[], created_by=self.user.id,
                         config={"status": "pending", "transcript_ids": ids})
        self.repo.add(g)
        self.repo.flush()
        self._dispatch(g)
        return self._summary(g)

    def list(self, project_id: str) -> list[GridSummaryOut]:
        self._project(project_id)
        return [self._summary(g) for g in self.repo.list_grids(project_id)]

    def get(self, grid_id: str) -> GridDetailOut:
        g = self._grid(grid_id)
        cites = Citations(self.repo.transcripts_by_id((g.config or {}).get("transcript_ids", [])))
        cells = [CellOut(participant_id=c.row_id, question_id=c.column_id,
                         status=(c.meta_data or {}).get("status", "not_discussed"),
                         summary=c.summary or "", citations=cites.resolve((c.meta_data or {}).get("citations")))
                 for c in self.repo.cells(g.id)]
        participants = [ParticipantOut(id=r["id"], transcript_id=r["transcript_id"],
                                       transcript_title=cites.title(r["transcript_id"]),
                                       speaker=r["speaker"], label=cites.label(r["transcript_id"], r["speaker"]))
                        for r in (g.rows or [])]
        return GridDetailOut(**self._summary(g).model_dump(),
                             questions=[QuestionOut(**q) for q in (g.columns or [])],
                             participants=participants, cells=cells)

    def update(self, grid_id: str, body: GridUpdateIn) -> GridSummaryOut:
        g = self._grid(grid_id)
        if body.name is not None:
            g.name = body.name.strip()
        if body.questions is not None and [q["text"] for q in (g.columns or [])] != body.questions:
            if (g.config or {}).get("status") == "running":
                raise BusinessRuleViolationException("grid_busy", "Wait for the current run to finish")
            g.columns = _questions(body.questions)
            self.repo.clear_results(g.id)
            g.config = {**(g.config or {}), "status": "pending", "error": None, "run_at": None,
                        "progress": {"done": 0, "total": 0}}
        self.repo.commit()
        self.repo.refresh(g)
        return self._summary(g)

    def run(self, grid_id: str) -> GridSummaryOut:
        g = self._grid(grid_id)
        if (g.config or {}).get("status") == "running":
            raise BusinessRuleViolationException("grid_busy", "This grid is already running")
        self._dispatch(g)
        return self._summary(g)

    def delete(self, grid_id: str) -> dict:
        g = self._grid(grid_id)
        self.repo.clear_results(g.id)
        self.repo.delete(g)
        self.repo.commit()
        return {"deleted": grid_id}

    # --- content analysis report (1d) ------------------------------------------------------

    def report(self, grid_id: str) -> ReportOut:
        g = self._grid(grid_id)
        summary = self._summary(g)
        r = self.repo.report(g.id)
        if not r:
            return ReportOut(grid_id=g.id, grid_name=g.name, status=summary.status,
                             mode=summary.mode, model=summary.model)
        cites = Citations(self.repo.transcripts_by_id((g.config or {}).get("transcript_ids", [])))
        stats = r.statistics or {}
        by_q = {f["question_id"]: f for f in (r.key_findings or [])}
        questions = []
        for q in g.columns or []:
            f = by_q.get(q["id"], {})
            cov = (stats.get("coverage") or {}).get(q["id"], {"discussed": 0, "total": 0})
            questions.append(QuestionReportOut(
                id=q["id"], text=q["text"], summary=f.get("summary", ""), coverage=CoverageOut(**cov),
                points=[KeyPointOut(text=p["text"], citations=cites.resolve(p.get("citations")))
                        for p in f.get("points", [])]))
        params = r.generation_params or {}
        return ReportOut(grid_id=g.id, grid_name=g.name, status=summary.status,
                         mode=params.get("mode"), model=params.get("model"), generated_at=r.generated_at,
                         interviews=stats.get("interviews", 0), participants=stats.get("participants", 0),
                         questions=questions)

    def _masker(self, g: AnalysisGrid) -> DeliverableMasker:
        return DeliverableMasker(self.repo.transcripts_by_id((g.config or {}).get("transcript_ids", [])).values())

    def report_docx(self, grid_id: str, mask_pii: bool = False) -> tuple[bytes, str]:
        """The content analysis as a Word document (Kadence delivers in Office formats).
        `mask_pii` swaps in the transcript Masked-view placeholders (UU PDP) for the client copy."""
        from docx import Document
        from docx.shared import Pt, RGBColor

        rep = self.report(grid_id)
        if not rep.questions:
            raise BusinessRuleViolationException("report_not_ready", "Run the analysis first")
        if mask_pii:
            rep = self._masker(self._grid(grid_id)).report(rep)

        doc = Document()
        doc.add_heading(f"Content analysis — {rep.grid_name}", level=0)
        meta = doc.add_paragraph()
        meta.add_run(f"{rep.interviews} interviews · {rep.participants} participants · "
                     f"generated {(rep.generated_at or datetime.utcnow()):%d %b %Y}"
                     + (" · extractive (no AI)" if rep.mode == "extractive" else "")
                     + (f" · {MASKED_NOTE}" if mask_pii else "")).italic = True

        def stamp(c: CitationOut) -> str:
            if c.start_sec is None:
                return ""
            s = int(c.start_sec)
            return f", {s // 60}:{s % 60:02d}"

        for q in rep.questions:
            doc.add_heading(q.text, level=1)
            cov = doc.add_paragraph()
            cov.add_run(f"{q.coverage.discussed} of {q.coverage.total} participants discussed this").italic = True
            if q.summary:
                doc.add_paragraph(q.summary)
            for p in q.points:
                doc.add_paragraph(p.text, style="List Bullet")
                for c in p.citations:
                    quote = doc.add_paragraph(style="Intense Quote")
                    quote.add_run(f"“{c.text}”").italic = True
                    src = quote.add_run(f"  — {c.speaker_label}, {c.transcript_title}{stamp(c)}")
                    src.font.size = Pt(9)
                    src.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

        if mask_pii:
            doc.add_heading("Method note", level=1)
            doc.add_paragraph(
                f"{MASKED_NOTE}: names, phone numbers, ID numbers, emails and similar details are replaced by "
                "placeholders; speakers are shown as Moderator / Participant n. Quotes are otherwise verbatim.")

        buf = io.BytesIO()
        doc.save(buf)
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", rep.grid_name).strip("_") or "analysis"
        return buf.getvalue(), f"content-analysis-{safe}{MASKED_SUFFIX if mask_pii else ''}.docx"

    def report_pptx(self, grid_id: str, mask_pii: bool = False) -> tuple[bytes, str]:
        """The grid + content analysis as a 16:9 PowerPoint deck (Kadence delivers in PPT)."""
        from .pptx_export import build_deck

        g = self._grid(grid_id)
        if self._summary(g).status != "done":
            raise BusinessRuleViolationException(
                "report_not_ready", "The analysis isn't finished yet. Wait for the run to complete, then export.")
        rep = self.report(grid_id)
        if not rep.questions:
            raise BusinessRuleViolationException("report_not_ready", "Run the analysis first")
        project = self.repo.get_project(g.project_id)
        detail = self.get(grid_id)
        if mask_pii:
            masker = self._masker(g)
            rep, detail = masker.report(rep), masker.grid(detail)
        data = build_deck(detail, rep, project.name if project else "", masked=mask_pii)
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", rep.grid_name).strip("_") or "analysis"
        return data, f"content-analysis-{safe}{MASKED_SUFFIX if mask_pii else ''}.pptx"
