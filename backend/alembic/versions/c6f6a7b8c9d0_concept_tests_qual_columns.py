"""concept_tests: qual_config + qual_results (qualitative concept testing, Phase 2e)

Revision ID: c6f6a7b8c9d0
Revises: c5e5f6a7b8c9
Create Date: 2026-12-01 18:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c6f6a7b8c9d0'
down_revision: Union[str, Sequence[str], None] = 'c5e5f6a7b8c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    cols = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("concept_tests")}
    for name in ("qual_config", "qual_results"):
        if name not in cols:
            op.add_column("concept_tests", sa.Column(name, sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("concept_tests", "qual_results")
    op.drop_column("concept_tests", "qual_config")
