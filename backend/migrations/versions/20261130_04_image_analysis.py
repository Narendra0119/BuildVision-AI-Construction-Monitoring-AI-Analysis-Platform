"""Add pending image-analysis metadata.

Revision ID: 20261130_04
Revises: 20261130_03
"""
from alembic import op
import sqlalchemy as sa


revision = "20261130_04"
down_revision = "20261130_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_image_analyses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "media_id",
            sa.Integer(),
            sa.ForeignKey("project_media.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="pending"
        ),
        sa.Column("quality_status", sa.String(length=20), nullable=False),
        sa.Column("image_width", sa.Integer(), nullable=False),
        sa.Column("image_height", sa.Integer(), nullable=False),
        sa.Column("sharpness_score", sa.Float(), nullable=False),
        sa.Column("quality_warnings", sa.JSON(), nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=True),
        sa.Column("model_version", sa.String(length=80), nullable=True),
        sa.Column("results", sa.JSON(), nullable=False),
        sa.Column("status_message", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'complete', 'failed')",
            name="ck_project_image_analysis_status",
        ),
        sa.CheckConstraint(
            "quality_status IN ('acceptable', 'review_required')",
            name="ck_project_image_analysis_quality_status",
        ),
        sa.UniqueConstraint("media_id", name="uq_project_image_analysis_media_id"),
    )
    op.create_index(
        "ix_project_image_analyses_media_id",
        "project_image_analyses",
        ["media_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_project_image_analyses_media_id",
        table_name="project_image_analyses",
    )
    op.drop_table("project_image_analyses")
