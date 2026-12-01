"""Add private construction media references.

Revision ID: 20261130_03
Revises: 20261130_02
"""
from alembic import op
import sqlalchemy as sa


revision = "20261130_03"
down_revision = "20261130_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_media",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "project_id",
            sa.Integer(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "site_id",
            sa.Integer(),
            sa.ForeignKey("sites.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "uploaded_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=10), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("cloudinary_public_id", sa.String(length=255), nullable=False),
        sa.Column("cloudinary_asset_id", sa.String(length=255), nullable=False),
        sa.Column("cloudinary_version", sa.Integer(), nullable=False),
        sa.Column("file_format", sa.String(length=20), nullable=False),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "resource_type IN ('image', 'video')",
            name="ck_project_media_resource_type",
        ),
        sa.CheckConstraint("file_size > 0", name="ck_project_media_file_size"),
        sa.UniqueConstraint("cloudinary_asset_id", name="uq_project_media_asset_id"),
    )
    op.create_index("ix_project_media_project_id", "project_media", ["project_id"])
    op.create_index("ix_project_media_site_id", "project_media", ["site_id"])
    op.create_index(
        "ix_project_media_uploaded_by_id", "project_media", ["uploaded_by_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_project_media_uploaded_by_id", table_name="project_media")
    op.drop_index("ix_project_media_site_id", table_name="project_media")
    op.drop_index("ix_project_media_project_id", table_name="project_media")
    op.drop_table("project_media")
