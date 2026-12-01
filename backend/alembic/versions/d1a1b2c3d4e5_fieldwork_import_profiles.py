"""Fieldwork QC: saved CAPI mapping profiles (fieldwork_import_profiles)

Revision ID: d1a1b2c3d4e5
Revises: c8b8c9d0e1f2
Create Date: 2026-12-01 00:00:00.000000

Idempotent and Postgres/SQLite compatible (creates the table only when absent).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d1a1b2c3d4e5"
down_revision: Union[str, Sequence[str], None] = "c8b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "fieldwork_import_profiles"


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if TABLE in inspector.get_table_names():
        return
    op.create_table(
        TABLE,
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("source_tool", sa.String(length=64), nullable=True),
        sa.Column("mapping", sa.JSON(), nullable=False),
        sa.Column("created_by", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["org_id"], ["orgs.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "name", name="uq_fw_import_profiles_org_name"),
    )
    op.create_index("ix_fieldwork_import_profiles_org_id", TABLE, ["org_id"])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if TABLE in inspector.get_table_names():
        op.drop_index("ix_fieldwork_import_profiles_org_id", table_name=TABLE)
        op.drop_table(TABLE)
