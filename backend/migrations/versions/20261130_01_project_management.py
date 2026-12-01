"""Add project management fields.

Revision ID: 20261130_01
Revises: 20261129_01
"""
from alembic import op
import sqlalchemy as sa


revision = "20261130_01"
down_revision = "20261129_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "projects",
        sa.Column("project_manager_id", sa.Integer(), nullable=True),
    )
    op.add_column("projects", sa.Column("start_date", sa.Date(), nullable=True))
    op.add_column("projects", sa.Column("end_date", sa.Date(), nullable=True))
    op.add_column(
        "projects",
        sa.Column("budget", sa.Numeric(14, 2), nullable=True),
    )
    op.add_column(
        "projects",
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="planning",
        ),
    )
    op.create_foreign_key(
        "fk_projects_project_manager_id_users",
        "projects",
        "users",
        ["project_manager_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_projects_project_manager_id",
        "projects",
        ["project_manager_id"],
    )
    op.create_check_constraint(
        "ck_project_status",
        "projects",
        "status IN ('planning', 'active', 'on_hold', 'completed', 'cancelled')",
    )
    op.create_check_constraint(
        "ck_project_budget_nonnegative",
        "projects",
        "budget IS NULL OR budget >= 0",
    )
    op.create_check_constraint(
        "ck_project_dates",
        "projects",
        "start_date IS NULL OR end_date IS NULL OR end_date >= start_date",
    )


def downgrade() -> None:
    op.drop_constraint("ck_project_dates", "projects", type_="check")
    op.drop_constraint(
        "ck_project_budget_nonnegative", "projects", type_="check"
    )
    op.drop_constraint("ck_project_status", "projects", type_="check")
    op.drop_index("ix_projects_project_manager_id", table_name="projects")
    op.drop_constraint(
        "fk_projects_project_manager_id_users", "projects", type_="foreignkey"
    )
    op.drop_column("projects", "status")
    op.drop_column("projects", "budget")
    op.drop_column("projects", "end_date")
    op.drop_column("projects", "start_date")
    op.drop_column("projects", "project_manager_id")
