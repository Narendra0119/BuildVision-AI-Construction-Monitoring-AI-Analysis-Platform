"""Add secure API integration metadata.

Revision ID: 20261201_01
Revises: 20261130_05
"""
from alembic import op
import sqlalchemy as sa


revision = "20261201_01"
down_revision = "20261130_05"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "api_integrations",
        sa.Column("integration_key", sa.String(length=50), primary_key=True),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("api_url", sa.String(length=2048), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="not_connected",
        ),
        sa.Column("settings", sa.JSON(), nullable=False),
        sa.Column("encrypted_credentials", sa.Text(), nullable=True),
        sa.Column("last_tested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=255), nullable=True),
        sa.Column(
            "updated_by_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "status IN ('connected', 'failed', 'not_connected')",
            name="ck_api_integrations_status",
        ),
    )


def downgrade() -> None:
    op.drop_table("api_integrations")
