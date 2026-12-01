"""reels: mask_pii (render title/quote cards and captions with masked personal data, UU PDP)

Revision ID: c7a7b8c9d0e1
Revises: c5e5f6a7b8c9
Create Date: 2026-12-01 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c7a7b8c9d0e1'
down_revision: Union[str, Sequence[str], None] = 'c5e5f6a7b8c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    existing = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("reels")}
    if "mask_pii" not in existing:
        op.add_column("reels", sa.Column("mask_pii", sa.Boolean(), nullable=False,
                                         server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("reels") as batch:
        batch.drop_column("mask_pii")
