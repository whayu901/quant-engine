"""clips: quote text, speakers and turn range (Phase 2 clips & highlight reels)

Revision ID: c3c3d4e5f6a7
Revises: b1a0c0d1e2f3
Create Date: 2026-12-01 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3c3d4e5f6a7'
down_revision: Union[str, Sequence[str], None] = 'b1a0c0d1e2f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_COLUMNS = [
    ("quote_text", sa.Text()),
    ("speakers", sa.JSON()),
    ("start_idx", sa.Integer()),
    ("end_idx", sa.Integer()),
]


def upgrade() -> None:
    existing = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("clips")}
    for name, type_ in _COLUMNS:
        if name not in existing:
            op.add_column("clips", sa.Column(name, type_, nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("clips") as batch:
        for name, _ in reversed(_COLUMNS):
            batch.drop_column(name)
