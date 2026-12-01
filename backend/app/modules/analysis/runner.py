"""Run an analysis grid end to end (called from the Celery task `run_analysis_grid`).

Loads the grid's transcripts, asks the analyst for participant x question cells (one call
per interview) and a question-by-question synthesis, and stores everything. Progress and
errors are written to grid.config so the UI can poll.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from ...models_phase2 import AnalysisGrid, ContentAnalysisReport, GridCell
from ..transcripts.dialogue import guess_role
from .engine import (
    ANSWERED, Analyst, AnalystError, InterviewDoc, Question, Turn, participants_of,
)
from .repository import AnalysisRepository


def _set_state(grid: AnalysisGrid, **changes) -> None:
    grid.config = {**(grid.config or {}), **changes}  # reassign so the JSON change is saved


def build_docs(transcripts) -> list[InterviewDoc]:
    docs = []
    for t in transcripts:
        roles = t.speaker_roles or {}
        turns = []
        for s in t.segments:
            if not (s.text or "").strip():
                continue
            spk = s.speaker or "Unknown"
            role = (roles.get(spk) or {}).get("role") or guess_role(spk)
            turns.append(Turn(t.id, s.idx, spk, role, s.text.strip(), s.start_sec))
        labels = {spk: (r or {}).get("label") for spk, r in roles.items()}
        docs.append(InterviewDoc(t.id, t.title, turns, participants_of(t.id, turns, labels)))
    return docs


def _friendly_error(exc: Exception) -> str:
    try:
        import anthropic
        if isinstance(exc, anthropic.AuthenticationError):
            return "The Anthropic API key was rejected. Check ANTHROPIC_API_KEY in .env."
        if isinstance(exc, anthropic.PermissionDeniedError):
            return "The Anthropic API key has no access to the analysis model."
        if isinstance(exc, anthropic.NotFoundError):
            return "The analysis model was not found. Check ANALYSIS_MODEL in .env."
        if isinstance(exc, anthropic.RateLimitError):
            return "Rate limited by the Anthropic API. Try running the analysis again in a minute."
        if isinstance(exc, anthropic.APIConnectionError):
            return "Could not reach the Anthropic API (network)."
        if isinstance(exc, anthropic.BadRequestError):
            msg = getattr(exc, "message", "") or str(exc)
            body = getattr(exc, "body", None)
            if isinstance(body, dict):
                msg = (body.get("error") or {}).get("message") or msg
            if "credit balance" in msg.lower():
                return ("The Anthropic account has no credits left. Add credits in the Anthropic "
                        "Console (Plans & Billing), then run the analysis again.")
            return f"The Anthropic API rejected the request: {msg[:300]}"
    except ImportError:
        pass
    if isinstance(exc, AnalystError):
        return str(exc)
    return f"Analysis failed: {str(exc)[:500]}"


def run_grid(repo: AnalysisRepository, grid_id: str, analyst: Analyst) -> None:
    grid: Optional[AnalysisGrid] = repo.get_grid(grid_id)
    if not grid:
        return
    try:
        cfg = grid.config or {}
        questions = [Question(c["id"], c["text"]) for c in (grid.columns or [])]
        transcripts = list(repo.transcripts_by_id(cfg.get("transcript_ids", [])).values())
        transcripts.sort(key=lambda t: cfg["transcript_ids"].index(t.id))
        docs = build_docs(transcripts)

        repo.clear_results(grid.id)
        grid.rows = [{"id": p.id, "transcript_id": p.transcript_id, "speaker": p.speaker}
                     for d in docs for p in d.participants]
        _set_state(grid, status="running", error=None, mode=analyst.mode, model=analyst.model,
                   progress={"done": 0, "total": len(docs) + 1})
        repo.commit()

        all_cells = []
        for i, doc in enumerate(docs, start=1):
            cells = analyst.analyze_interview(doc, questions)
            for c in cells:
                repo.add(GridCell(grid_id=grid.id, row_id=c.participant_id, column_id=c.question_id,
                                  summary=c.summary, content=c.summary,
                                  meta_data={"status": c.status, "citations": c.citations}))
            all_cells.extend(cells)
            _set_state(grid, progress={"done": i, "total": len(docs) + 1})
            repo.commit()

        turns = {t.key: t for d in docs for t in d.turns}
        participants = {p.id: p for d in docs for p in d.participants}
        synthesis = analyst.synthesize(questions, all_cells, turns, participants)

        coverage = {}
        for q in questions:
            q_cells = [c for c in all_cells if c.question_id == q.id]
            coverage[q.id] = {"discussed": sum(c.status == ANSWERED for c in q_cells), "total": len(q_cells)}

        repo.add(ContentAnalysisReport(
            org_id=grid.org_id, project_id=grid.project_id, grid_id=grid.id,
            title=f"Content analysis — {grid.name}", report_type="question_by_question",
            key_findings=[{"question_id": s.question_id, "summary": s.summary,
                           "points": [{"text": p.text, "citations": p.citations} for p in s.points]}
                          for s in synthesis],
            statistics={"interviews": len(docs), "participants": len(participants), "coverage": coverage},
            generation_params={"mode": analyst.mode, "model": analyst.model},
            generated_at=datetime.utcnow(),
        ))
        _set_state(grid, status="done", progress={"done": len(docs) + 1, "total": len(docs) + 1},
                   run_at=datetime.utcnow().isoformat())
        repo.commit()
    except Exception as exc:  # noqa: BLE001 — any failure becomes a visible grid error
        repo.rollback()
        grid = repo.get_grid(grid_id)
        if grid:
            _set_state(grid, status="error", error=_friendly_error(exc))
            repo.commit()
