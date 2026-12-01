from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    DefectComment,
    DefectHistory,
    DefectPhoto,
    Project,
    ProjectDefect,
    ProjectMedia,
    ProjectMember,
    Site,
    User,
)
from app.db.session import get_db
from app.dependencies import get_current_user, require_roles
from app.routers.projects import require_project_access
from app.schemas import (
    DefectCommentCreate,
    DefectCommentRead,
    DefectCreate,
    DefectHistoryRead,
    DefectPhotoAttach,
    DefectRead,
    DefectReviewStatus,
    DefectReviewUpdate,
    DefectUpdate,
)


router = APIRouter(
    prefix="/projects/{project_id}/defects", tags=["defect management"]
)
admin_router = APIRouter(prefix="/admin/defects", tags=["defect management"])


def defect_query():
    return select(ProjectDefect).options(
        selectinload(ProjectDefect.creator),
        selectinload(ProjectDefect.assignee),
        selectinload(ProjectDefect.reviewer),
        selectinload(ProjectDefect.photos).selectinload(DefectPhoto.media),
    )


def get_project_defect(
    project_id: int, defect_id: int, db: Session, user: User
) -> ProjectDefect:
    project = require_project_access(project_id, user, db)
    defect = db.scalar(
        defect_query().where(
            ProjectDefect.id == defect_id,
            ProjectDefect.project_id == project.id,
        )
    )
    if defect is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Defect not found"
        )
    return defect


def get_admin_defect(defect_id: int, db: Session) -> ProjectDefect:
    defect = db.scalar(defect_query().where(ProjectDefect.id == defect_id))
    if defect is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Defect not found"
        )
    return defect


def validate_site(project_id: int, site_id: int | None, db: Session) -> None:
    if site_id is None:
        return
    site = db.scalar(
        select(Site.id).where(Site.id == site_id, Site.project_id == project_id)
    )
    if site is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Site must belong to this project",
        )


def validate_assignee(
    project: Project, user_id: int | None, db: Session
) -> None:
    if user_id is None:
        return
    user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Assignee must be an active project participant",
        )
    if user_id == project.project_manager_id:
        return
    membership = db.scalar(
        select(ProjectMember.id).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == user_id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Assignee must be an active project participant",
        )


def validate_photos(
    project_id: int, media_ids: list[int], db: Session
) -> list[ProjectMedia]:
    if len(media_ids) != len(set(media_ids)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A photograph can only be attached once",
        )
    if not media_ids:
        return []
    photos = list(
        db.scalars(
            select(ProjectMedia).where(
                ProjectMedia.id.in_(media_ids),
                ProjectMedia.project_id == project_id,
                ProjectMedia.resource_type == "image",
            )
        ).all()
    )
    if len(photos) != len(media_ids):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Photographs must be uploaded images belonging to this project",
        )
    return photos


def add_history(
    defect: ProjectDefect,
    actor_id: int,
    event_type: str,
    changes: dict[str, object],
) -> None:
    defect.history.append(
        DefectHistory(
            actor_id=actor_id,
            event_type=event_type,
            changes=changes,
        )
    )


@router.get("", response_model=list[DefectRead])
def list_project_defects(
    project_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ProjectDefect]:
    project = require_project_access(project_id, user, db)
    return list(
        db.scalars(
            defect_query()
            .where(ProjectDefect.project_id == project.id)
            .order_by(ProjectDefect.created_at.desc(), ProjectDefect.id.desc())
        ).all()
    )


@router.post(
    "", response_model=DefectRead, status_code=status.HTTP_201_CREATED
)
def create_project_defect(
    project_id: int,
    payload: DefectCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectDefect:
    project = require_project_access(project_id, user, db)
    validate_site(project.id, payload.site_id, db)
    validate_assignee(project, payload.assigned_to_id, db)
    photos = validate_photos(project.id, payload.photo_media_ids, db)
    defect = ProjectDefect(
        project_id=project.id,
        site_id=payload.site_id,
        title=payload.title,
        description=payload.description,
        severity=payload.severity,
        priority=payload.priority,
        created_by_id=user.id,
        assigned_to_id=payload.assigned_to_id,
    )
    defect.photos.extend(
        DefectPhoto(media=photo, attached_by_id=user.id) for photo in photos
    )
    add_history(
        defect,
        user.id,
        "created",
        {
            "title": payload.title,
            "severity": payload.severity,
            "priority": payload.priority,
            "status": "open",
        },
    )
    db.add(defect)
    db.commit()
    return get_project_defect(project.id, defect.id, db, user)


@router.get("/{defect_id}", response_model=DefectRead)
def read_project_defect(
    project_id: int,
    defect_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectDefect:
    return get_project_defect(project_id, defect_id, db, user)


@router.patch("/{defect_id}", response_model=DefectRead)
def update_project_defect(
    project_id: int,
    defect_id: int,
    payload: DefectUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectDefect:
    defect = get_project_defect(project_id, defect_id, db, user)
    project = defect.project
    changes = payload.model_dump(exclude_unset=True)
    if "assigned_to_id" in changes:
        validate_assignee(project, changes["assigned_to_id"], db)

    audit_changes: dict[str, object] = {}
    for field, new_value in changes.items():
        old_value = getattr(defect, field)
        if old_value == new_value:
            continue
        if field == "assigned_to_id":
            audit_changes[field] = {"from": old_value, "to": new_value}
        else:
            audit_changes[field] = {"from": old_value, "to": new_value}
        setattr(defect, field, new_value)
    if "status" in audit_changes:
        defect.resolved_at = (
            datetime.now(timezone.utc) if defect.status == "resolved" else None
        )
    if audit_changes:
        defect.updated_at = datetime.now(timezone.utc)
        add_history(defect, user.id, "updated", audit_changes)
        db.commit()
    return get_project_defect(project_id, defect.id, db, user)


@router.post(
    "/{defect_id}/photos",
    response_model=DefectRead,
    status_code=status.HTTP_201_CREATED,
)
def attach_defect_photo(
    project_id: int,
    defect_id: int,
    payload: DefectPhotoAttach,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectDefect:
    defect = get_project_defect(project_id, defect_id, db, user)
    photo = validate_photos(defect.project_id, [payload.media_id], db)[0]
    existing = db.scalar(
        select(DefectPhoto.id).where(
            DefectPhoto.defect_id == defect.id,
            DefectPhoto.media_id == photo.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Photograph is already attached to this defect",
        )
    defect.photos.append(DefectPhoto(media=photo, attached_by_id=user.id))
    add_history(
        defect,
        user.id,
        "photo_attached",
        {"media_id": photo.id, "filename": photo.original_filename},
    )
    defect.updated_at = datetime.now(timezone.utc)
    db.commit()
    return get_project_defect(project_id, defect.id, db, user)


@router.get(
    "/{defect_id}/comments", response_model=list[DefectCommentRead]
)
def list_defect_comments(
    project_id: int,
    defect_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[DefectComment]:
    defect = get_project_defect(project_id, defect_id, db, user)
    return list(
        db.scalars(
            select(DefectComment)
            .options(selectinload(DefectComment.author))
            .where(DefectComment.defect_id == defect.id)
            .order_by(DefectComment.created_at, DefectComment.id)
        ).all()
    )


@router.post(
    "/{defect_id}/comments",
    response_model=DefectCommentRead,
    status_code=status.HTTP_201_CREATED,
)
def add_defect_comment(
    project_id: int,
    defect_id: int,
    payload: DefectCommentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DefectComment:
    defect = get_project_defect(project_id, defect_id, db, user)
    comment = DefectComment(
        defect_id=defect.id, author_id=user.id, body=payload.body
    )
    db.add(comment)
    db.flush()
    add_history(defect, user.id, "comment_added", {"comment_id": comment.id})
    defect.updated_at = datetime.now(timezone.utc)
    db.commit()
    return db.scalar(
        select(DefectComment)
        .options(selectinload(DefectComment.author))
        .where(DefectComment.id == comment.id)
    )


@router.get(
    "/{defect_id}/history", response_model=list[DefectHistoryRead]
)
def list_defect_history(
    project_id: int,
    defect_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[DefectHistory]:
    defect = get_project_defect(project_id, defect_id, db, user)
    return list(
        db.scalars(
            select(DefectHistory)
            .options(selectinload(DefectHistory.actor))
            .where(DefectHistory.defect_id == defect.id)
            .order_by(DefectHistory.created_at, DefectHistory.id)
        ).all()
    )


@admin_router.get("", response_model=list[DefectRead])
def list_admin_defects(
    review_status: DefectReviewStatus = Query(default="pending"),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
) -> list[ProjectDefect]:
    return list(
        db.scalars(
            defect_query()
            .where(ProjectDefect.review_status == review_status)
            .order_by(ProjectDefect.created_at, ProjectDefect.id)
        ).all()
    )


@admin_router.patch("/{defect_id}/review", response_model=DefectRead)
def review_defect(
    defect_id: int,
    payload: DefectReviewUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
) -> ProjectDefect:
    defect = get_admin_defect(defect_id, db)
    old_status = defect.review_status
    old_note = defect.review_note
    defect.review_status = payload.review_status
    defect.review_note = payload.review_note
    defect.reviewed_by_id = admin.id
    defect.reviewed_at = datetime.now(timezone.utc)
    defect.updated_at = defect.reviewed_at
    add_history(
        defect,
        admin.id,
        "admin_reviewed",
        {
            "review_status": {"from": old_status, "to": payload.review_status},
            "review_note": {"from": old_note, "to": payload.review_note},
        },
    )
    db.commit()
    return get_admin_defect(defect.id, db)
