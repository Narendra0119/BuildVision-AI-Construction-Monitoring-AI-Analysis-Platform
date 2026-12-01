from typing import Any, BinaryIO

import cloudinary
import cloudinary.uploader
import cloudinary.utils

from app.core.config import settings


class CloudinaryNotConfiguredError(RuntimeError):
    pass


def configure_cloudinary() -> None:
    if not all(
        (
            settings.cloudinary_cloud_name,
            settings.cloudinary_api_key,
            settings.cloudinary_api_secret,
        )
    ):
        raise CloudinaryNotConfiguredError("Cloudinary credentials are not configured")

    cloudinary.config(
        cloud_name=settings.cloudinary_cloud_name,
        api_key=settings.cloudinary_api_key,
        api_secret=settings.cloudinary_api_secret,
        secure=True,
    )


def upload_private_media(
    file: BinaryIO, resource_type: str, project_id: int, site_id: int, public_id: str
) -> dict[str, Any]:
    configure_cloudinary()
    return cloudinary.uploader.upload(
        file,
        resource_type=resource_type,
        type="authenticated",
        folder=f"buildvision/projects/{project_id}/sites/{site_id}",
        public_id=public_id,
        overwrite=False,
        unique_filename=False,
        timeout=180,
    )


def delete_private_media(public_id: str, resource_type: str) -> dict[str, Any]:
    configure_cloudinary()
    return cloudinary.uploader.destroy(
        public_id,
        resource_type=resource_type,
        type="authenticated",
        invalidate=True,
    )


def private_media_delivery_url(
    public_id: str, resource_type: str, version: int, file_format: str
) -> str:
    configure_cloudinary()
    url, _ = cloudinary.utils.cloudinary_url(
        public_id,
        resource_type=resource_type,
        type="authenticated",
        version=version,
        format=file_format,
        secure=True,
        sign_url=True,
    )
    return url
