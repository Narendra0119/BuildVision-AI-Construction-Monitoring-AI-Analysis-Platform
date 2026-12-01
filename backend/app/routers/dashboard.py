from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models import (
    DefectHistory,
    Project,
    ProjectDefect,
    ProjectMember,
    ProjectProgressEntry,
    Site,
    User,
)
from app.db.session import get_db
from app.dependencies import get_current_user
from app.schemas import (
    DashboardActivityRead,
    DashboardProjectProgressRead,
    DashboardStatsRead,
)


router = APIRouter(prefix="/dashboard", tags=["dashboard"])
OPEN_DEFECT_STATUSES = ("open", "in_progress")
HIGH_PRIORITIES = ("high", "urgent")


def _activity_summary(event_type: str, title: str) -> str:
    if event_type == "created":
        return f"Reported defect: {title}"
    if event_type == "comment_added":
        return f"Commented on defect: {title}"
    if event_type == "admin_reviewed":
        return f"Reviewed defect: {title}"
    return f"Updated defect: {title}"


def _timestamp_key(value: datetime) -> float:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.timestamp()


@router.get("/stats", response_model=DashboardStatsRead)
def read_dashboard_stats(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DashboardStatsRead:
    project_query = select(Project).order_by(Project.id)
    if not any(role.name == "admin" for role in user.roles):
        project_query = project_query.where(
            or_(
                Project.project_manager_id == user.id,
                Project.id.in_(
                    select(ProjectMember.project_id).where(
                        ProjectMember.user_id == user.id
                    )
                ),
            )
        )
    projects = list(db.scalars(project_query).all())
    project_ids = [project.id for project in projects]
    if not project_ids:
        return DashboardStatsRead(
            total_projects=0,
            active_projects=0,
            total_sites=0,
            open_defects=0,
            high_priority_defects=0,
            overall_progress_percent=None,
            progress_projects=[],
            recent_activity=[],
        )

    total_sites = db.scalar(
        select(func.count(Site.id)).where(Site.project_id.in_(project_ids))
    ) or 0
    open_defects = db.scalar(
        select(func.count(ProjectDefect.id)).where(
            ProjectDefect.project_id.in_(project_ids),
            ProjectDefect.status.in_(OPEN_DEFECT_STATUSES),
        )
    ) or 0
    high_priority_defects = db.scalar(
        select(func.count(ProjectDefect.id)).where(
            ProjectDefect.project_id.in_(project_ids),
            ProjectDefect.status.in_(OPEN_DEFECT_STATUSES),
            ProjectDefect.priority.in_(HIGH_PRIORITIES),
        )
    ) or 0

    progress_entries = list(
        db.execute(
            select(ProjectProgressEntry, Project.name)
            .join(Project, Project.id == ProjectProgressEntry.project_id)
            .where(ProjectProgressEntry.project_id.in_(project_ids))
            .order_by(
                ProjectProgressEntry.project_id,
                ProjectProgressEntry.progress_date.desc(),
                ProjectProgressEntry.recorded_at.desc(),
                ProjectProgressEntry.id.desc(),
            )
        ).all()
    )
    latest_progress: dict[int, DashboardProjectProgressRead] = {}
    for entry, project_name in progress_entries:
        if entry.project_id not in latest_progress:
            latest_progress[entry.project_id] = DashboardProjectProgressRead(
                project_id=entry.project_id,
                project_name=project_name,
                actual_percent=entry.actual_percent,
                progress_date=entry.progress_date,
            )
    progress_projects = list(latest_progress.values())
    average_progress = (
        float(
            sum(
                (item.actual_percent for item in progress_projects),
                start=Decimal("0"),
            )
            / len(progress_projects)
        )
        if progress_projects
        else None
    )

    progress_activity = list(
        db.execute(
            select(
                ProjectProgressEntry,
                Project.name,
                User.full_name,
            )
            .join(Project, Project.id == ProjectProgressEntry.project_id)
            .join(User, User.id == ProjectProgressEntry.created_by_id)
            .where(ProjectProgressEntry.project_id.in_(project_ids))
            .order_by(
                ProjectProgressEntry.recorded_at.desc(),
                ProjectProgressEntry.id.desc(),
            )
            .limit(10)
        ).all()
    )
    defect_activity = list(
        db.execute(
            select(
                DefectHistory,
                ProjectDefect.title,
                ProjectDefect.project_id,
                Project.name,
                User.full_name,
            )
            .join(ProjectDefect, ProjectDefect.id == DefectHistory.defect_id)
            .join(Project, Project.id == ProjectDefect.project_id)
            .join(User, User.id == DefectHistory.actor_id)
            .where(ProjectDefect.project_id.in_(project_ids))
            .order_by(DefectHistory.created_at.desc(), DefectHistory.id.desc())
            .limit(10)
        ).all()
    )
    activities = [
        DashboardActivityRead(
            id=f"progress-{entry.id}",
            event_type="progress_updated",
            actor_name=actor_name,
            project_id=entry.project_id,
            project_name=project_name,
            summary=f"Submitted a progress report ({entry.actual_percent}%).",
            occurred_at=entry.recorded_at,
        )
        for entry, project_name, actor_name in progress_activity
    ]
    activities.extend(
        DashboardActivityRead(
            id=f"defect-{history.id}",
            event_type=history.event_type,
            actor_name=actor_name,
            project_id=project_id,
            project_name=project_name,
            summary=_activity_summary(history.event_type, title),
            occurred_at=history.created_at,
        )
        for history, title, project_id, project_name, actor_name in defect_activity
    )
    activities.sort(key=lambda activity: _timestamp_key(activity.occurred_at), reverse=True)

    return DashboardStatsRead(
        total_projects=len(projects),
        active_projects=sum(project.status == "active" for project in projects),
        total_sites=total_sites,
        open_defects=open_defects,
        high_priority_defects=high_priority_defects,
        overall_progress_percent=average_progress,
        progress_projects=progress_projects,
        recent_activity=activities[:10],
    )
