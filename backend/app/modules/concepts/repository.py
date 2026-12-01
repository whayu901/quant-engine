"""Concepts — Model layer: persistence on the existing `concept_tests` table.

concept_tests.concepts = concept definitions, .metrics = evaluation dimensions,
.qual_config = run state, .qual_results = cells + synthesis. Qualitative studies are marked
test_type="qualitative" so they can be told apart from legacy quantitative tests.
"""

from __future__ import annotations

from typing import Optional

from ...models_phase4 import ConceptTest
from ..analysis.repository import AnalysisRepository

QUALITATIVE = "qualitative"


class ConceptRepository(AnalysisRepository):
    def get_study(self, study_id: str) -> Optional[ConceptTest]:
        t = self._owned(ConceptTest, study_id)
        return t if t and t.test_type == QUALITATIVE else None

    def list_studies(self, project_id: str) -> list[ConceptTest]:
        return (self.db.query(ConceptTest)
                .filter(ConceptTest.org_id == self.org_id, ConceptTest.project_id == project_id,
                        ConceptTest.test_type == QUALITATIVE)
                .order_by(ConceptTest.created_at.desc())
                .all())
