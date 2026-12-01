from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import Project, ProjectMember, Site, User
from app.db.session import get_db
from app.dependencies import get_current_user
from app.schemas import (
    ProjectCreate,
    ProjectParticipantRead,
    ProjectRead,
    SiteCreate,
    SiteRead,
)


router = APIRouter(prefix="/projects", tags=["projects"])


def require_project_member(project_id: int, user_id: int, db: Session) -> Project:
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            or_(
                Project.project_manager_id == user_id,
                Project.id.in_(
                    select(ProjectMember.project_id).where(
                        ProjectMember.user_id == user_id
                    )
                ),
            ),
        )
    )
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )
    return project


def require_project_access(project_id: int, user: User, db: Session) -> Project:
    if any(role.name == "admin" for role in user.roles):
        project = db.get(Project, project_id)
        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
            )
        return project
    return require_project_member(project_id, user.id, db)


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Project:
    project = Project(
        name=payload.name,
        description=payload.description,
        created_by_id=user.id,
    )
    project.memberships.append(ProjectMember(user_id=user.id, role="owner"))
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=list[ProjectRead])
def list_projects(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[Project]:
    if any(role.name == "admin" for role in user.roles):
        return list(db.scalars(select(Project).order_by(Project.id)).all())

    memberships = select(ProjectMember.project_id).where(
        ProjectMember.user_id == user.id
    )
    return list(
        db.scalars(
            select(Project)
            .where(
                or_(
                    Project.project_manager_id == user.id,
                    Project.id.in_(memberships),
                )
            )
            .order_by(Project.id)
        ).all()
    )


@router.get("/{project_id}", response_model=ProjectRead)
def read_project(
    project_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Project:
    return require_project_access(project_id, user, db)


@router.post(
    "/{project_id}/sites",
    response_model=SiteRead,
    status_code=status.HTTP_201_CREATED,
)
def create_site(
    project_id: int,
    payload: SiteCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Site:
    project = require_project_member(project_id, user.id, db)
    membership = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == user.id,
        )
    )
    if membership is None or membership.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Project owner access required",
        )

    site = Site(
        project_id=project.id,
        name=payload.name,
        location=payload.location,
        created_by_id=user.id,
    )
    db.add(site)
    db.commit()
    db.refresh(site)
    return site


@router.get("/{project_id}/sites", response_model=list[SiteRead])
def list_sites(
    project_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[Site]:
    project = require_project_access(project_id, user, db)
    return list(
        db.scalars(
            select(Site).where(Site.project_id == project.id).order_by(Site.id)
        ).all()
    )


@router.get(
    "/{project_id}/participants",
    response_model=list[ProjectParticipantRead],
)
def list_project_participants(
    project_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[User]:
    project = require_project_access(project_id, user, db)
    membership_ids = select(ProjectMember.user_id).where(
        ProjectMember.project_id == project.id
    )
    return list(
        db.scalars(
            select(User)
            .where(
                User.is_active.is_(True),
                or_(
                    User.id == project.project_manager_id,
                    User.id.in_(membership_ids),
                ),
            )
            .order_by(User.full_name, User.id)
        ).all()
    )
