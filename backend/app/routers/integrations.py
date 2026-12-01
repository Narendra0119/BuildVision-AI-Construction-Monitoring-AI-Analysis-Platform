import ipaddress
import json
import re
import socket
from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.db.models import ApiIntegration, User
from app.db.session import get_db
from app.dependencies import require_roles
from app.schemas import (
    ApiIntegrationConfigure,
    ApiIntegrationRead,
    ApiIntegrationTestResult,
)


router = APIRouter(prefix="/admin/integrations", tags=["API integrations"])

INTEGRATIONS = {
    "ai-vision": (
        "AI Vision API",
        "Connect your computer-vision service for image analysis.",
    ),
    "cloudinary": (
        "Cloudinary API",
        "Connect media storage and delivery for construction assets.",
    ),
    "bim-ifc": (
        "BIM / IFC integration",
        "Connect your building information model service.",
    ),
    "drone": (
        "Drone API",
        "Connect aerial capture and drone survey services.",
    ),
    "email": (
        "Email API",
        "Connect your email delivery provider.",
    ),
}


def _fernet() -> Fernet:
    key = app_settings.integration_encryption_key
    if not key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Integration encryption is not configured on the server",
        )
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Integration encryption is not configured correctly",
        ) from None


def _check_public_https_url(api_url: str) -> None:
    parsed = urlsplit(api_url)
    host = parsed.hostname
    if parsed.scheme != "https" or not host:
        raise ValueError("Use a public HTTPS API endpoint.")

    try:
        addresses = {
            ipaddress.ip_address(result[4][0])
            for result in socket.getaddrinfo(host, parsed.port or 443)
        }
    except (OSError, ValueError):
        raise ValueError("The API hostname could not be resolved.") from None

    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("The API hostname must resolve only to public IP addresses.")


def check_connection(
    integration_key: str,
    api_url: str,
    api_key: str,
    api_secret: str | None,
    integration_settings: dict[str, str | int | float | bool],
) -> tuple[bool, str]:
    try:
        _check_public_https_url(api_url)
    except ValueError as exc:
        return False, str(exc)

    headers: dict[str, str] = {}
    auth: tuple[str, str] | None = None
    if integration_key == "cloudinary":
        if not api_secret:
            return False, "Cloudinary requires both an API key and API secret."
        auth = (api_key, api_secret)
    else:
        header_name = str(integration_settings.get("api_key_header", "Authorization"))
        scheme = str(integration_settings.get("api_key_scheme", "Bearer"))
        if not re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", header_name):
            return False, "The API key header name is invalid."
        headers[header_name] = f"{scheme} {api_key}" if scheme != "none" else api_key

    try:
        response = httpx.get(
            api_url,
            headers=headers,
            auth=auth,
            timeout=8.0,
            follow_redirects=False,
        )
    except httpx.TimeoutException:
        return False, "The API request timed out."
    except httpx.RequestError:
        return False, "Could not reach the API endpoint."

    if not 200 <= response.status_code < 300:
        return False, f"The API returned HTTP {response.status_code}."
    return True, "The API connection was validated successfully."


def _serialize_integration(
    integration_key: str, record: ApiIntegration | None
) -> dict[str, object]:
    display_name, description = INTEGRATIONS[integration_key]
    return {
        "integration_key": integration_key,
        "display_name": display_name,
        "description": description,
        "api_url": record.api_url if record else None,
        "status": record.status if record else "not_connected",
        "settings": record.settings if record else {},
        "last_tested_at": record.last_tested_at if record else None,
        "last_error": record.last_error if record else None,
        "updated_at": record.updated_at if record else None,
    }


def _require_integration(integration_key: str) -> None:
    if integration_key not in INTEGRATIONS:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration not found",
        )


def _validate_required_settings(
    integration_key: str, payload: ApiIntegrationConfigure
) -> None:
    cloud_name = payload.settings.get("cloud_name")
    if integration_key == "cloudinary" and (
        not isinstance(cloud_name, str) or not cloud_name.strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cloudinary requires a cloud_name setting",
        )


def _record_for(integration_key: str, db: Session) -> ApiIntegration | None:
    return db.get(ApiIntegration, integration_key)


@router.get("", response_model=list[ApiIntegrationRead])
def list_integrations(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
) -> list[dict[str, object]]:
    records = {
        record.integration_key: record
        for record in db.scalars(
            select(ApiIntegration).order_by(ApiIntegration.integration_key)
        ).all()
    }
    return [
        _serialize_integration(integration_key, records.get(integration_key))
        for integration_key in INTEGRATIONS
    ]


@router.post("/{integration_key}/test", response_model=ApiIntegrationTestResult)
def test_integration(
    integration_key: str,
    payload: ApiIntegrationConfigure,
    _admin: User = Depends(require_roles("admin")),
) -> dict[str, str]:
    _require_integration(integration_key)
    _validate_required_settings(integration_key, payload)
    success, message = check_connection(
        integration_key,
        payload.api_url,
        payload.api_key.get_secret_value(),
        payload.api_secret.get_secret_value() if payload.api_secret else None,
        payload.settings,
    )
    return {
        "status": "connected" if success else "failed",
        "message": message,
    }


@router.put("/{integration_key}", response_model=ApiIntegrationRead)
def configure_integration(
    integration_key: str,
    payload: ApiIntegrationConfigure,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
) -> dict[str, object]:
    _require_integration(integration_key)
    _validate_required_settings(integration_key, payload)
    success, message = check_connection(
        integration_key,
        payload.api_url,
        payload.api_key.get_secret_value(),
        payload.api_secret.get_secret_value() if payload.api_secret else None,
        payload.settings,
    )
    now = datetime.now(timezone.utc)
    record = _record_for(integration_key, db)
    if record is None:
        record = ApiIntegration(
            integration_key=integration_key,
            display_name=INTEGRATIONS[integration_key][0],
            api_url=payload.api_url,
            settings=payload.settings,
            updated_by_id=admin.id,
        )
        db.add(record)

    record.api_url = payload.api_url
    record.settings = payload.settings
    record.status = "connected" if success else "failed"
    record.last_tested_at = now
    record.last_error = None if success else message
    record.updated_by_id = admin.id
    if success:
        credentials = {
            "api_key": payload.api_key.get_secret_value(),
            "api_secret": (
                payload.api_secret.get_secret_value() if payload.api_secret else None
            ),
        }
        record.encrypted_credentials = _fernet().encrypt(
            json.dumps(credentials).encode("utf-8")
        ).decode("ascii")
    else:
        record.encrypted_credentials = None

    db.commit()
    db.refresh(record)
    return _serialize_integration(integration_key, record)


@router.post("/{integration_key}/disconnect", response_model=ApiIntegrationRead)
def disconnect_integration(
    integration_key: str,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
) -> dict[str, object]:
    _require_integration(integration_key)
    record = _record_for(integration_key, db)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This integration is not configured",
        )

    record.status = "not_connected"
    record.encrypted_credentials = None
    record.last_error = None
    record.updated_by_id = admin.id
    db.commit()
    db.refresh(record)
    return _serialize_integration(integration_key, record)


def decrypt_credentials(record: ApiIntegration) -> dict[str, str | None]:
    if not record.encrypted_credentials:
        raise ValueError("Integration credentials are unavailable")
    try:
        return json.loads(
            _fernet().decrypt(record.encrypted_credentials.encode("ascii"))
        )
    except (InvalidToken, UnicodeEncodeError, json.JSONDecodeError):
        raise ValueError("Integration credentials could not be decrypted") from None
