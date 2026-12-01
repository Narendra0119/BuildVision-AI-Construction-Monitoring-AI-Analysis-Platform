"""Add project defect tracking, comments, photos, and audit history.

Revision ID: 20261130_05
Revises: 20261130_04
"""
from alembic import op
import sqlalchemy as sa


revision = "20261130_05"
down_revision = "20261130_04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_defects",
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
            sa.ForeignKey("sites.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="open"),
        sa.Column(
            "review_status", sa.String(length=20), nullable=False,
            server_default="pending"
        ),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column(
            "created_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "assigned_to_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "reviewed_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_project_defect_severity",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')",
            name="ck_project_defect_priority",
        ),
        sa.CheckConstraint(
            "status IN ('open', 'in_progress', 'resolved', 'closed')",
            name="ck_project_defect_status",
        ),
        sa.CheckConstraint(
            "review_status IN ('pending', 'approved', 'rejected')",
            name="ck_project_defect_review_status",
        ),
    )
    op.create_index("ix_project_defects_project_id", "project_defects", ["project_id"])
    op.create_index("ix_project_defects_site_id", "project_defects", ["site_id"])
    op.create_index(
        "ix_project_defects_created_by_id", "project_defects", ["created_by_id"]
    )
    op.create_index(
        "ix_project_defects_assigned_to_id", "project_defects", ["assigned_to_id"]
    )

    op.create_table(
        "defect_photos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "defect_id",
            sa.Integer(),
            sa.ForeignKey("project_defects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "media_id",
            sa.Integer(),
            sa.ForeignKey("project_media.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "attached_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "attached_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("defect_id", "media_id", name="uq_defect_photo_media"),
    )
    op.create_index("ix_defect_photos_defect_id", "defect_photos", ["defect_id"])
    op.create_index("ix_defect_photos_media_id", "defect_photos", ["media_id"])

    op.create_table(
        "defect_comments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "defect_id",
            sa.Integer(),
            sa.ForeignKey("project_defects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "author_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_defect_comments_defect_id", "defect_comments", ["defect_id"])
    op.create_index("ix_defect_comments_author_id", "defect_comments", ["author_id"])

    op.create_table(
        "defect_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "defect_id",
            sa.Integer(),
            sa.ForeignKey("project_defects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "actor_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("changes", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_defect_history_defect_id", "defect_history", ["defect_id"])
    op.create_index("ix_defect_history_actor_id", "defect_history", ["actor_id"])


def downgrade() -> None:
    op.drop_index("ix_defect_history_actor_id", table_name="defect_history")
    op.drop_index("ix_defect_history_defect_id", table_name="defect_history")
    op.drop_table("defect_history")
    op.drop_index("ix_defect_comments_author_id", table_name="defect_comments")
    op.drop_index("ix_defect_comments_defect_id", table_name="defect_comments")
    op.drop_table("defect_comments")
    op.drop_index("ix_defect_photos_media_id", table_name="defect_photos")
    op.drop_index("ix_defect_photos_defect_id", table_name="defect_photos")
    op.drop_table("defect_photos")
    op.drop_index("ix_project_defects_assigned_to_id", table_name="project_defects")
    op.drop_index("ix_project_defects_created_by_id", table_name="project_defects")
    op.drop_index("ix_project_defects_site_id", table_name="project_defects")
    op.drop_index("ix_project_defects_project_id", table_name="project_defects")
    op.drop_table("project_defects")
