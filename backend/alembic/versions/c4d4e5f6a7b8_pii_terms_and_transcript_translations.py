"""project_pii_terms + transcript_translations (PII masking, translation)

Revision ID: c4d4e5f6a7b8
Revises: b1a0c0d1e2f3
Create Date: 2026-12-01 12:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c4d4e5f6a7b8'
down_revision: Union[str, Sequence[str], None] = 'b1a0c0d1e2f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    existing = set(sa.inspect(op.get_bind()).get_table_names())
    if "project_pii_terms" not in existing:
        op.create_table(
            "project_pii_terms",
            sa.Column("project_id", sa.String(32), sa.ForeignKey("projects.id", ondelete="CASCADE"),
                      primary_key=True),
            sa.Column("org_id", sa.String(32), sa.ForeignKey("orgs.id"), nullable=False),
            sa.Column("terms", sa.JSON(), nullable=False),
            sa.Column("updated_at", sa.DateTime()),
        )
        op.create_index("ix_project_pii_terms_org_id", "project_pii_terms", ["org_id"])
    if "transcript_translations" not in existing:
        op.create_table(
            "transcript_translations",
            sa.Column("id", sa.String(32), primary_key=True),
            sa.Column("org_id", sa.String(32), sa.ForeignKey("orgs.id"), nullable=False),
            sa.Column("transcript_id", sa.String(32), sa.ForeignKey("transcripts.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("language", sa.String(8), nullable=False),
            sa.Column("status", sa.String(16), nullable=False),
            sa.Column("segments", sa.JSON()),
            sa.Column("masked", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("mode", sa.String(16)),
            sa.Column("model", sa.String(64)),
            sa.Column("error", sa.Text()),
            sa.Column("progress_done", sa.Integer(), server_default="0"),
            sa.Column("progress_total", sa.Integer(), server_default="0"),
            sa.Column("tokens", sa.Integer(), server_default="0"),
            sa.Column("created_at", sa.DateTime()),
            sa.Column("updated_at", sa.DateTime()),
            sa.UniqueConstraint("transcript_id", "language", name="uq_transcript_translation_lang"),
        )
        op.create_index("ix_transcript_translations_org_id", "transcript_translations", ["org_id"])
        op.create_index("ix_transcript_translations_transcript_id", "transcript_translations", ["transcript_id"])


def downgrade() -> None:
    op.drop_table("transcript_translations")
    op.drop_table("project_pii_terms")
