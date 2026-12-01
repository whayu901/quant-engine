"""transcripts.speaker_roles: label each speaker as researcher or participant

Revision ID: b1a0c0d1e2f3
Revises: 0c2580351b01
Create Date: 2026-12-01 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b1a0c0d1e2f3'
down_revision: Union[str, Sequence[str], None] = '0c2580351b01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "speaker_roles" not in {c["name"] for c in inspector.get_columns("transcripts")}:
        op.add_column("transcripts", sa.Column("speaker_roles", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("transcripts", "speaker_roles")
