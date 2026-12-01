"""Analysis — Model layer: persistence for grids, cells and content-analysis reports.

Reuses the existing tables (`analysis_grids`, `grid_cells`, `content_analysis_reports`):
grid.columns = research questions, grid.rows = participants, grid.config = run state,
cell.meta_data = {status, citations}, report.key_findings = per-question synthesis.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from ... import models
from ...models_phase2 import AnalysisGrid, ContentAnalysisReport, GridCell

READY_STATUSES = ("ready", "done", "completed")   # "completed": legacy ingestion + seed


class AnalysisRepository:
    def __init__(self, db: Session, org_id: str):
        self.db = db
        self.org_id = org_id

    def _owned(self, model, obj_id: str):
        obj = self.db.get(model, obj_id)
        return obj if obj and getattr(obj, "org_id", None) == self.org_id else None

    # --- projects / transcripts ------------------------------------------------

    def get_project(self, project_id: str) -> Optional[models.Project]:
        return self._owned(models.Project, project_id)

    def ready_transcripts(self, project_id: str) -> list[models.Transcript]:
        """Transcripts that finished transcription and have speaker turns."""
        ts = (self.db.query(models.Transcript)
              .filter(models.Transcript.org_id == self.org_id,
                      models.Transcript.project_id == project_id,
                      models.Transcript.transcription_status.in_(READY_STATUSES))
              .order_by(models.Transcript.created_at.asc())
              .all())
        return [t for t in ts if t.segments]

    def transcripts_by_id(self, ids: list[str]) -> dict[str, models.Transcript]:
        if not ids:
            return {}
        rows = (self.db.query(models.Transcript)
                .filter(models.Transcript.org_id == self.org_id, models.Transcript.id.in_(ids))
                .all())
        return {t.id: t for t in rows}

    # --- grids ---------------------------------------------------------------------

    def get_grid(self, grid_id: str) -> Optional[AnalysisGrid]:
        return self._owned(AnalysisGrid, grid_id)

    def list_grids(self, project_id: str) -> list[AnalysisGrid]:
        return (self.db.query(AnalysisGrid)
                .filter(AnalysisGrid.org_id == self.org_id, AnalysisGrid.project_id == project_id)
                .order_by(AnalysisGrid.created_at.desc())
                .all())

    def cells(self, grid_id: str) -> list[GridCell]:
        return self.db.query(GridCell).filter(GridCell.grid_id == grid_id).all()

    def report(self, grid_id: str) -> Optional[ContentAnalysisReport]:
        return (self.db.query(ContentAnalysisReport)
                .filter(ContentAnalysisReport.org_id == self.org_id,
                        ContentAnalysisReport.grid_id == grid_id)
                .order_by(ContentAnalysisReport.generated_at.desc())
                .first())

    def clear_results(self, grid_id: str) -> None:
        self.db.query(GridCell).filter(GridCell.grid_id == grid_id).delete(synchronize_session=False)
        (self.db.query(ContentAnalysisReport)
         .filter(ContentAnalysisReport.grid_id == grid_id)
         .delete(synchronize_session=False))

    # --- unit of work -----------------------------------------------------------------

    def add(self, obj) -> None:
        self.db.add(obj)

    def delete(self, obj) -> None:
        self.db.delete(obj)

    def flush(self) -> None:
        self.db.flush()

    def commit(self) -> None:
        self.db.commit()

    def rollback(self) -> None:
        self.db.rollback()

    def refresh(self, obj) -> None:
        self.db.refresh(obj)
