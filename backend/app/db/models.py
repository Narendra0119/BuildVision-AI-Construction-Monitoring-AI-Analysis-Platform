from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


user_roles = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
)


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(255))
    users: Mapped[list["User"]] = relationship(
        secondary=user_roles, back_populates="roles"
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    roles: Mapped[list[Role]] = relationship(
        secondary=user_roles, back_populates="users", lazy="selectin"
    )
    project_memberships: Mapped[list["ProjectMember"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    created_projects: Mapped[list["Project"]] = relationship(
        back_populates="creator", foreign_keys="Project.created_by_id"
    )
    managed_projects: Mapped[list["Project"]] = relationship(
        back_populates="manager", foreign_keys="Project.project_manager_id"
    )
    progress_updates: Mapped[list["ProjectProgressEntry"]] = relationship(
        back_populates="author", foreign_keys="ProjectProgressEntry.created_by_id"
    )
    uploaded_media: Mapped[list["ProjectMedia"]] = relationship(
        back_populates="uploader", foreign_keys="ProjectMedia.uploaded_by_id"
    )


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint(
            "status IN ('planning', 'active', 'on_hold', 'completed', 'cancelled')",
            name="ck_project_status",
        ),
        CheckConstraint(
            "budget IS NULL OR budget >= 0",
            name="ck_project_budget_nonnegative",
        ),
        CheckConstraint(
            "start_date IS NULL OR end_date IS NULL OR end_date >= start_date",
            name="ck_project_dates",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    project_manager_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    budget: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    status: Mapped[str] = mapped_column(
        String(20), default="planning", server_default="planning", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    creator: Mapped[User] = relationship(
        back_populates="created_projects", foreign_keys=[created_by_id]
    )
    manager: Mapped[User | None] = relationship(
        back_populates="managed_projects", foreign_keys=[project_manager_id]
    )
    memberships: Mapped[list["ProjectMember"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    sites: Mapped[list["Site"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    progress_updates: Mapped[list["ProjectProgressEntry"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    media_items: Mapped[list["ProjectMedia"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    defects: Mapped[list["ProjectDefect"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class ProjectMember(Base):
    __tablename__ = "project_members"
    __table_args__ = (
        UniqueConstraint("project_id", "user_id", name="uq_project_member"),
        CheckConstraint(
            "membership_role IN ('owner', 'member')",
            name="ck_project_member_role",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(
        "membership_role", String(20), default="member", nullable=False
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    project: Mapped[Project] = relationship(back_populates="memberships")
    user: Mapped[User] = relationship(back_populates="project_memberships")


class Site(Base):
    __tablename__ = "sites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    location: Mapped[str | None] = mapped_column(String(255))
    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    project: Mapped[Project] = relationship(back_populates="sites")
    media_items: Mapped[list["ProjectMedia"]] = relationship(
        back_populates="site", cascade="all, delete-orphan"
    )


class ProjectProgressEntry(Base):
    __tablename__ = "project_progress_updates"
    __table_args__ = (
        CheckConstraint(
            "planned_percent >= 0 AND planned_percent <= 100",
            name="ck_progress_planned_percent",
        ),
        CheckConstraint(
            "actual_percent >= 0 AND actual_percent <= 100",
            name="ck_progress_actual_percent",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    progress_date: Mapped[date] = mapped_column(Date, nullable=False)
    planned_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    actual_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    work_description: Mapped[str] = mapped_column(Text, nullable=False)
    completed_activities: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    pending_activities: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    project: Mapped[Project] = relationship(back_populates="progress_updates")
    author: Mapped[User] = relationship(back_populates="progress_updates")


class ProjectMedia(Base):
    __tablename__ = "project_media"
    __table_args__ = (
        CheckConstraint(
            "resource_type IN ('image', 'video')",
            name="ck_project_media_resource_type",
        ),
        CheckConstraint("file_size > 0", name="ck_project_media_file_size"),
        UniqueConstraint("cloudinary_asset_id", name="uq_project_media_asset_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(10), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    cloudinary_public_id: Mapped[str] = mapped_column(String(255), nullable=False)
    cloudinary_asset_id: Mapped[str] = mapped_column(String(255), nullable=False)
    cloudinary_version: Mapped[int] = mapped_column(Integer, nullable=False)
    file_format: Mapped[str] = mapped_column(String(20), nullable=False)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    duration_seconds: Mapped[float | None] = mapped_column(Float)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    project: Mapped[Project] = relationship(back_populates="media_items")
    site: Mapped[Site] = relationship(back_populates="media_items")
    uploader: Mapped[User] = relationship(
        back_populates="uploaded_media", foreign_keys=[uploaded_by_id]
    )
    analysis: Mapped["ProjectImageAnalysis | None"] = relationship(
        back_populates="media", cascade="all, delete-orphan", uselist=False
    )
    defect_attachments: Mapped[list["DefectPhoto"]] = relationship(
        back_populates="media", cascade="all, delete-orphan"
    )


class ProjectImageAnalysis(Base):
    __tablename__ = "project_image_analyses"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'complete', 'failed')",
            name="ck_project_image_analysis_status",
        ),
        CheckConstraint(
            "quality_status IN ('acceptable', 'review_required')",
            name="ck_project_image_analysis_quality_status",
        ),
        UniqueConstraint("media_id", name="uq_project_image_analysis_media_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    media_id: Mapped[int] = mapped_column(
        ForeignKey("project_media.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), default="pending", server_default="pending", nullable=False
    )
    quality_status: Mapped[str] = mapped_column(String(20), nullable=False)
    image_width: Mapped[int] = mapped_column(Integer, nullable=False)
    image_height: Mapped[int] = mapped_column(Integer, nullable=False)
    sharpness_score: Mapped[float] = mapped_column(Float, nullable=False)
    quality_warnings: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    model_name: Mapped[str | None] = mapped_column(String(120))
    model_version: Mapped[str | None] = mapped_column(String(80))
    results: Mapped[list[dict[str, object]]] = mapped_column(
        JSON, default=list, nullable=False
    )
    status_message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    media: Mapped[ProjectMedia] = relationship(back_populates="analysis")


class ApiIntegration(Base):
    __tablename__ = "api_integrations"

    integration_key: Mapped[str] = mapped_column(String(50), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    api_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default="not_connected", server_default="not_connected",
        nullable=False,
    )
    settings: Mapped[dict[str, str | int | float | bool]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    encrypted_credentials: Mapped[str | None] = mapped_column(Text)
    last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(255))
    updated_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now,
        server_default=func.now(),
    )


class ProjectDefect(Base):
    __tablename__ = "project_defects"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('low', 'medium', 'high', 'critical')",
            name="ck_project_defect_severity",
        ),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')",
            name="ck_project_defect_priority",
        ),
        CheckConstraint(
            "status IN ('open', 'in_progress', 'resolved', 'closed')",
            name="ck_project_defect_status",
        ),
        CheckConstraint(
            "review_status IN ('pending', 'approved', 'rejected')",
            name="ck_project_defect_review_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    site_id: Mapped[int | None] = mapped_column(
        ForeignKey("sites.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default="open", server_default="open", nullable=False
    )
    review_status: Mapped[str] = mapped_column(
        String(20), default="pending", server_default="pending", nullable=False
    )
    review_note: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    assigned_to_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now,
        server_default=func.now()
    )

    project: Mapped[Project] = relationship(back_populates="defects")
    site: Mapped[Site | None] = relationship()
    creator: Mapped[User] = relationship(foreign_keys=[created_by_id])
    assignee: Mapped[User | None] = relationship(foreign_keys=[assigned_to_id])
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by_id])
    photos: Mapped[list["DefectPhoto"]] = relationship(
        back_populates="defect", cascade="all, delete-orphan"
    )
    comments: Mapped[list["DefectComment"]] = relationship(
        back_populates="defect", cascade="all, delete-orphan"
    )
    history: Mapped[list["DefectHistory"]] = relationship(
        back_populates="defect", cascade="all, delete-orphan"
    )


class DefectPhoto(Base):
    __tablename__ = "defect_photos"
    __table_args__ = (
        UniqueConstraint("defect_id", "media_id", name="uq_defect_photo_media"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    defect_id: Mapped[int] = mapped_column(
        ForeignKey("project_defects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_id: Mapped[int] = mapped_column(
        ForeignKey("project_media.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attached_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    attached_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    defect: Mapped[ProjectDefect] = relationship(back_populates="photos")
    media: Mapped[ProjectMedia] = relationship(back_populates="defect_attachments")
    attached_by: Mapped[User] = relationship()


class DefectComment(Base):
    __tablename__ = "defect_comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    defect_id: Mapped[int] = mapped_column(
        ForeignKey("project_defects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    defect: Mapped[ProjectDefect] = relationship(back_populates="comments")
    author: Mapped[User] = relationship()


class DefectHistory(Base):
    __tablename__ = "defect_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    defect_id: Mapped[int] = mapped_column(
        ForeignKey("project_defects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    changes: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    defect: Mapped[ProjectDefect] = relationship(back_populates="history")
    actor: Mapped[User] = relationship()
