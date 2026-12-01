import logging

import cloudinary.exceptions
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Project, ProjectMedia, ProjectMember, Site, User
from app.db.session import get_db
from app.dependencies import require_roles
from app.media_storage import CloudinaryNotConfiguredError, delete_private_media
from app.schemas import (
    ProjectManagementCreate,
    ProjectManagementRead,
    ProjectManagementUpdate,
    SiteCreate,
    SiteRead,
)


router = APIRouter(prefix="/admin/projects", tags=["project management"])
logger = logging.getLogger(__name__)


def get_management_project(project_id: int, db: Session) -> Project:
    project = db.scalar(
        select(Project)
        .options(selectinload(Project.manager), selectinload(Project.sites))
        .where(Project.id == project_id)
    )
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )
    return project


def validate_manager(manager_id: int | None, db: Session) -> None:
    if manager_id is None:
        return
    manager = db.scalar(
        select(User).where(User.id == manager_id, User.is_active.is_(True))
    )
    if manager is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Project manager must be an active user",
        )


@router.get("", response_model=list[ProjectManagementRead])
def list_managed_projects(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
) -> list[Project]:
    return list(
        db.scalars(
            select(Project)
            .options(selectinload(Project.manager), selectinload(Project.sites))
            .order_by(Project.id)
        ).all()
    )


@router.post(
    "",
    response_model=ProjectManagementRead,
    status_code=status.HTTP_201_CREATED,
)
def create_managed_project(
    payload: ProjectManagementCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
) -> Project:
    validate_manager(payload.project_manager_id, db)
    project = Project(
        **payload.model_dump(),
        created_by_id=admin.id,
    )
    project.memberships.append(ProjectMember(user_id=admin.id, role="owner"))
    db.add(project)
    db.commit()
    return get_management_project(project.id, db)


@router.get("/{project_id}", response_model=ProjectManagementRead)
def read_managed_project(
    project_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
) -> Project:
    return get_management_project(project_id, db)


@router.patch("/{project_id}", response_model=ProjectManagementRead)
def update_managed_project(
    project_id: int,
    payload: ProjectManagementUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
) -> Project:
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one project field is required",
        )

    project = get_management_project(project_id, db)
    if "project_manager_id" in changes:
        validate_manager(changes["project_manager_id"], db)

    start_date = changes.get("start_date", project.start_date)
    end_date = changes.get("end_date", project.end_date)
    if start_date is not None and end_date is not None and end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_date must be on or after start_date",
        )

    for field, value in changes.items():
        setattr(project, field, value)
    db.commit()
    return get_management_project(project.id, db)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_managed_project(
    project_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
) -> Response:
    project = get_management_project(project_id, db)
    media_items = db.scalars(
        select(ProjectMedia).where(ProjectMedia.project_id == project.id)
    ).all()
    for media in media_items:
        try:
            delete_private_media(
                media.cloudinary_public_id,
                media.resource_type,
            )
        except CloudinaryNotConfiguredError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Cloudinary must be configured before deleting project media.",
            ) from exc
        except cloudinary.exceptions.Error as exc:
            logger.exception(
                "Could not remove Cloudinary media %s during project deletion",
                media.id,
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Cloudinary could not remove this project's media.",
            ) from exc
    db.delete(project)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{project_id}/sites",
    response_model=SiteRead,
    status_code=status.HTTP_201_CREATED,
)
def add_project_site(
    project_id: int,
    payload: SiteCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
) -> Site:
    project = get_management_project(project_id, db)
    site = Site(
        project_id=project.id,
        name=payload.name,
        location=payload.location,
        created_by_id=admin.id,
    )
    db.add(site)
    db.commit()
    db.refresh(site)
    return site
