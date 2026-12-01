from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import ProjectProgressEntry, User
from app.db.session import get_db
from app.dependencies import get_current_user
from app.routers.projects import require_project_access
from app.schemas import ProjectProgressCreate, ProjectProgressRead


router = APIRouter(
    prefix="/projects/{project_id}/progress",
    tags=["construction progress"],
)


@router.get("", response_model=list[ProjectProgressRead])
def list_project_progress(
    project_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ProjectProgressEntry]:
    project = require_project_access(project_id, user, db)
    return list(
        db.scalars(
            select(ProjectProgressEntry)
            .options(selectinload(ProjectProgressEntry.author))
            .where(ProjectProgressEntry.project_id == project.id)
            .order_by(
                ProjectProgressEntry.progress_date.desc(),
                ProjectProgressEntry.recorded_at.desc(),
                ProjectProgressEntry.id.desc(),
            )
        ).all()
    )


@router.post(
    "",
    response_model=ProjectProgressRead,
    status_code=status.HTTP_201_CREATED,
)
def create_project_progress(
    project_id: int,
    payload: ProjectProgressCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectProgressEntry:
    project = require_project_access(project_id, user, db)
    entry = ProjectProgressEntry(
        project_id=project.id,
        created_by_id=user.id,
        **payload.model_dump(),
    )
    db.add(entry)
    db.commit()
    return db.scalars(
        select(ProjectProgressEntry)
        .options(selectinload(ProjectProgressEntry.author))
        .where(ProjectProgressEntry.id == entry.id)
    ).one()
