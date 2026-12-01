import logging
from pathlib import PurePosixPath
from uuid import uuid4

import cloudinary.exceptions
import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql import Select
from starlette.background import BackgroundTask

from app.db.models import ProjectImageAnalysis, ProjectMedia, Site, User
from app.db.session import get_db
from app.dependencies import get_current_user
from app.image_analysis import (
    ANALYSIS_PENDING_MESSAGE,
    InvalidImageError,
    inspect_image,
)
from app.media_storage import (
    CloudinaryNotConfiguredError,
    delete_private_media,
    private_media_delivery_url,
    upload_private_media,
)
from app.routers.projects import require_project_access
from app.schemas import ProjectImageAnalysisRead, ProjectMediaRead


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/projects/{project_id}/media", tags=["construction media"])

IMAGE_MAX_BYTES = 10 * 1024 * 1024
VIDEO_MAX_BYTES = 100 * 1024 * 1024
UPLOAD_CHUNK_BYTES = 1024 * 1024

SUPPORTED_FILES = {
    ".jpg": ("image/jpeg", "image"),
    ".jpeg": ("image/jpeg", "image"),
    ".png": ("image/png", "image"),
    ".webp": ("image/webp", "image"),
    ".mp4": ("video/mp4", "video"),
    ".mov": ("video/quicktime", "video"),
    ".webm": ("video/webm", "video"),
}


def validate_filename(filename: str | None) -> tuple[str, str, int]:
    safe_name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    if (
        not safe_name
        or len(safe_name) > 255
        or any(ord(character) < 32 or ord(character) == 127 for character in safe_name)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A valid filename of 1 to 255 characters is required.",
        )

    file_type = SUPPORTED_FILES.get(PurePosixPath(safe_name).suffix.lower())
    if file_type is None:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Supported formats are JPEG, PNG, WebP, MP4, MOV, and WebM.",
        )
    mime_type, resource_type = file_type
    maximum_size = IMAGE_MAX_BYTES if resource_type == "image" else VIDEO_MAX_BYTES
    return safe_name, mime_type, maximum_size


def validate_signature(prefix: bytes, filename: str, mime_type: str) -> None:
    extension = PurePosixPath(filename).suffix.lower()
    is_valid = False
    if mime_type == "image/jpeg":
        is_valid = prefix.startswith(b"\xff\xd8\xff")
    elif mime_type == "image/png":
        is_valid = prefix.startswith(b"\x89PNG\r\n\x1a\n")
    elif mime_type == "image/webp":
        is_valid = (
            len(prefix) >= 12
            and prefix[:4] == b"RIFF"
            and prefix[8:12] == b"WEBP"
        )
    elif mime_type in {"video/mp4", "video/quicktime"}:
        is_valid = len(prefix) >= 12 and prefix[4:8] == b"ftyp"
    elif mime_type == "video/webm":
        is_valid = prefix.startswith(b"\x1a\x45\xdf\xa3")

    expected_mime_type = SUPPORTED_FILES[extension][0]
    if mime_type != expected_mime_type or not is_valid:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="The file content does not match its supported extension and media type.",
        )


def read_and_validate_upload(
    upload: UploadFile, filename: str, mime_type: str, maximum_size: int
) -> int:
    prefix = upload.file.read(12)
    validate_signature(prefix, filename, mime_type)
    size = len(prefix)
    if size > maximum_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {maximum_size // (1024 * 1024)} MB size limit.",
        )
    while True:
        chunk = upload.file.read(UPLOAD_CHUNK_BYTES)
        if not chunk:
            break
        size += len(chunk)
        if size > maximum_size:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds the {maximum_size // (1024 * 1024)} MB size limit.",
            )
    if size == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The uploaded file is empty.",
        )
    upload.file.seek(0)
    return size


def require_site(project_id: int, site_id: int, db: Session) -> Site:
    site = db.scalar(
        select(Site).where(Site.id == site_id, Site.project_id == project_id)
    )
    if site is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Site not found"
        )
    return site


def media_query(db: Session, project_id: int) -> Select[tuple[ProjectMedia]]:
    return (
        select(ProjectMedia)
        .options(
            selectinload(ProjectMedia.site),
            selectinload(ProjectMedia.uploader),
        )
        .where(ProjectMedia.project_id == project_id)
    )


@router.get("", response_model=list[ProjectMediaRead])
def list_project_media(
    project_id: int,
    site_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ProjectMedia]:
    project = require_project_access(project_id, user, db)
    query = media_query(db, project.id)
    if site_id is not None:
        require_site(project.id, site_id, db)
        query = query.where(ProjectMedia.site_id == site_id)
    return list(
        db.scalars(
            query.order_by(ProjectMedia.uploaded_at.desc(), ProjectMedia.id.desc())
        ).all()
    )


@router.post("", response_model=ProjectMediaRead, status_code=status.HTTP_201_CREATED)
def upload_project_media(
    project_id: int,
    site_id: int = Query(gt=0),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectMedia:
    project = require_project_access(project_id, user, db)
    site = require_site(project.id, site_id, db)
    filename, mime_type, maximum_size = validate_filename(file.filename)
    if file.content_type != mime_type:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="The declared content type does not match the supported file type.",
        )

    file_size = read_and_validate_upload(file, filename, mime_type, maximum_size)
    resource_type = SUPPORTED_FILES[PurePosixPath(filename).suffix.lower()][1]
    image_quality = None
    if resource_type == "image":
        image_bytes = file.file.read()
        file.file.seek(0)
        try:
            _, image_quality = inspect_image(image_bytes)
        except InvalidImageError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

    public_id = uuid4().hex
    try:
        result = upload_private_media(
            file.file, resource_type, project.id, site.id, public_id
        )
    except CloudinaryNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Media storage is not configured. Contact your administrator.",
        ) from exc
    except cloudinary.exceptions.Error as exc:
        logger.exception("Cloudinary upload failed for project %s", project.id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Cloudinary could not store the uploaded file.",
        ) from exc

    required_result_fields = (
        "public_id",
        "asset_id",
        "resource_type",
        "version",
        "format",
    )
    if any(not result.get(field) for field in required_result_fields):
        returned_public_id = result.get("public_id")
        returned_resource_type = result.get("resource_type")
        if returned_public_id and returned_resource_type:
            try:
                delete_private_media(returned_public_id, returned_resource_type)
            except (CloudinaryNotConfiguredError, cloudinary.exceptions.Error):
                logger.exception(
                    "Could not remove incomplete Cloudinary upload for project %s",
                    project.id,
                )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Cloudinary returned incomplete media metadata.",
        )

    media = ProjectMedia(
        project_id=project.id,
        site_id=site.id,
        uploaded_by_id=user.id,
        original_filename=filename,
        mime_type=mime_type,
        resource_type=resource_type,
        file_size=file_size,
        cloudinary_public_id=result["public_id"],
        cloudinary_asset_id=result["asset_id"],
        cloudinary_version=result["version"],
        file_format=result["format"],
        width=result.get("width"),
        height=result.get("height"),
        duration_seconds=result.get("duration"),
    )
    db.add(media)
    if image_quality is not None:
        db.add(
            ProjectImageAnalysis(
                media=media,
                status="pending",
                quality_status=image_quality.status,
                image_width=image_quality.width,
                image_height=image_quality.height,
                sharpness_score=image_quality.sharpness_score,
                quality_warnings=image_quality.warnings,
                model_name=None,
                model_version=None,
                results=[],
                status_message=ANALYSIS_PENDING_MESSAGE,
            )
        )
    try:
        db.commit()
        db.refresh(media)
    except SQLAlchemyError as exc:
        db.rollback()
        try:
            delete_private_media(result["public_id"], resource_type)
        except (CloudinaryNotConfiguredError, cloudinary.exceptions.Error):
            logger.exception(
                "Could not remove unreferenced Cloudinary upload for project %s",
                project.id,
            )
        logger.exception("Could not save uploaded media for project %s", project.id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The uploaded file could not be recorded.",
        ) from exc

    return db.scalars(
        media_query(db, project.id).where(ProjectMedia.id == media.id)
    ).one()


@router.get(
    "/{media_id}/analysis",
    response_model=ProjectImageAnalysisRead,
)
def read_project_image_analysis(
    project_id: int,
    media_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectImageAnalysis:
    project = require_project_access(project_id, user, db)
    analysis = db.scalar(
        select(ProjectImageAnalysis)
        .join(ProjectMedia)
        .where(
            ProjectImageAnalysis.media_id == media_id,
            ProjectMedia.project_id == project.id,
        )
    )
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image analysis not found",
        )
    return analysis


@router.get("/{media_id}/file")
async def read_project_media_file(
    project_id: int,
    media_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    project = require_project_access(project_id, user, db)
    media = db.scalar(
        select(ProjectMedia).where(
            ProjectMedia.id == media_id,
            ProjectMedia.project_id == project.id,
        )
    )
    if media is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Media not found"
        )

    try:
        delivery_url = private_media_delivery_url(
            media.cloudinary_public_id,
            media.resource_type,
            media.cloudinary_version,
            media.file_format,
        )
    except CloudinaryNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Media storage is not configured. Contact your administrator.",
        ) from exc

    client = httpx.AsyncClient(
        follow_redirects=True,
        timeout=httpx.Timeout(connect=10, read=60, write=10, pool=10),
    )
    try:
        upstream = await client.send(
            client.build_request("GET", delivery_url),
            stream=True,
        )
    except httpx.HTTPError as exc:
        await client.aclose()
        logger.exception("Cloudinary media delivery failed for media %s", media.id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The private media file could not be retrieved.",
        ) from exc

    if upstream.status_code != status.HTTP_200_OK:
        await upstream.aclose()
        await client.aclose()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The private media file could not be retrieved.",
        )

    headers = {
        "Cache-Control": "private, no-store",
        "Content-Disposition": "inline",
        "X-Content-Type-Options": "nosniff",
    }
    content_length = upstream.headers.get("content-length")
    if content_length is not None:
        headers["Content-Length"] = content_length

    async def close_stream() -> None:
        await upstream.aclose()
        await client.aclose()

    return StreamingResponse(
        upstream.aiter_bytes(),
        media_type=media.mime_type,
        headers=headers,
        background=BackgroundTask(close_stream),
    )
