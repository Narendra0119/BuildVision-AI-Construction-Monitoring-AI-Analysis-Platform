"""Add daily construction progress records.

Revision ID: 20261130_02
Revises: 20261130_01
"""
from alembic import op
import sqlalchemy as sa


revision = "20261130_02"
down_revision = "20261130_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_progress_updates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "project_id",
            sa.Integer(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("progress_date", sa.Date(), nullable=False),
        sa.Column("planned_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("actual_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("work_description", sa.Text(), nullable=False),
        sa.Column("completed_activities", sa.JSON(), nullable=False),
        sa.Column("pending_activities", sa.JSON(), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "planned_percent >= 0 AND planned_percent <= 100",
            name="ck_progress_planned_percent",
        ),
        sa.CheckConstraint(
            "actual_percent >= 0 AND actual_percent <= 100",
            name="ck_progress_actual_percent",
        ),
    )
    op.create_index(
        "ix_project_progress_updates_project_id",
        "project_progress_updates",
        ["project_id"],
    )
    op.create_index(
        "ix_project_progress_updates_created_by_id",
        "project_progress_updates",
        ["created_by_id"],
    )
    op.create_index(
        "ix_project_progress_project_date",
        "project_progress_updates",
        ["project_id", "progress_date"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_project_progress_project_date",
        table_name="project_progress_updates",
    )
    op.drop_index(
        "ix_project_progress_updates_created_by_id",
        table_name="project_progress_updates",
    )
    op.drop_index(
        "ix_project_progress_updates_project_id",
        table_name="project_progress_updates",
    )
    op.drop_table("project_progress_updates")
