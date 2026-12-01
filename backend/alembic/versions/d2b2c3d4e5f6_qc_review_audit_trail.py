"""QC review audit trail: qc_review_events + qc_flags.reviewed_at

Revision ID: d2b2c3d4e5f6
Revises: c8b8c9d0e1f2
Create Date: 2026-12-01

Idempotent and Postgres/SQLite compatible. Existing reviewed flags are NOT
given invented timestamps: reviewed_at stays NULL, which the API reports as
"reviewed, time unknown".
"""
from alembic import op
import sqlalchemy as sa

revision = "d2b2c3d4e5f6"
down_revision = "c8b8c9d0e1f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    if "qc_flags" in tables:
        cols = {c["name"] for c in insp.get_columns("qc_flags")}
        if "reviewed_at" not in cols:
            op.add_column("qc_flags", sa.Column("reviewed_at", sa.DateTime(), nullable=True))

    if "qc_review_events" not in tables:
        op.create_table(
            "qc_review_events",
            sa.Column("id", sa.String(length=32), nullable=False),
            sa.Column("org_id", sa.String(length=32), nullable=False),
            sa.Column("batch_id", sa.String(length=32), nullable=False),
            sa.Column("interview_id", sa.String(length=32), nullable=True),
            sa.Column("flag_id", sa.String(length=32), nullable=True),
            sa.Column("actor_id", sa.String(length=32), nullable=True),
            sa.Column("actor_name", sa.String(length=255), nullable=True),
            sa.Column("action", sa.String(length=32), nullable=False),
            sa.Column("check", sa.String(length=64), nullable=True),
            sa.Column("severity", sa.String(length=16), nullable=True),
            sa.Column("interviewer_id", sa.String(length=128), nullable=True),
            sa.Column("from_status", sa.String(length=32), nullable=True),
            sa.Column("to_status", sa.String(length=32), nullable=True),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("qc_status_before", sa.String(length=32), nullable=True),
            sa.Column("qc_status_after", sa.String(length=32), nullable=True),
            sa.Column("qc_score_before", sa.Float(), nullable=True),
            sa.Column("qc_score_after", sa.Float(), nullable=True),
            sa.Column("meta", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["org_id"], ["orgs.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        for col in ("org_id", "batch_id", "interview_id", "flag_id", "action"):
            op.create_index(f"ix_qc_review_events_{col}", "qc_review_events", [col])
        op.create_index("ix_qc_review_events_batch_created", "qc_review_events",
                        ["batch_id", "created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if "qc_review_events" in insp.get_table_names():
        op.drop_table("qc_review_events")
    if "qc_flags" in insp.get_table_names():
        cols = {c["name"] for c in insp.get_columns("qc_flags")}
        if "reviewed_at" in cols:
            with op.batch_alter_table("qc_flags") as b:
                b.drop_column("reviewed_at")
