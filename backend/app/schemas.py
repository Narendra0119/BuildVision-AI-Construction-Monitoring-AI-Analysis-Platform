import re
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import (
    AliasPath,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    SecretStr,
    field_validator,
    field_serializer,
    model_validator,
)


Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
ProjectName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)
]
ProjectStatus = Literal["planning", "active", "on_hold", "completed", "cancelled"]
ProjectBudget = Annotated[
    Decimal, Field(ge=0, max_digits=14, decimal_places=2)
]
ProgressPercent = Annotated[
    Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)
]
ActivityDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)
]
WorkDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
]
IntegrationStatus = Literal["connected", "failed", "not_connected"]
IntegrationSettings = dict[str, str | int | float | bool]


class ApiIntegrationConfigure(BaseModel):
    api_url: Annotated[str, Field(min_length=1, max_length=2048)]
    api_key: Annotated[SecretStr, Field(min_length=1, max_length=4096)]
    api_secret: Annotated[SecretStr | None, Field(max_length=4096)] = None
    settings: IntegrationSettings = Field(default_factory=dict)

    @field_validator("api_key", "api_secret")
    @classmethod
    def validate_credential_characters(
        cls, value: SecretStr | None
    ) -> SecretStr | None:
        if value is not None and any(character in value.get_secret_value() for character in "\r\n"):
            raise ValueError("Credentials must not contain line breaks")
        return value

    @field_validator("api_url")
    @classmethod
    def validate_api_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        try:
            parsed.port
        except ValueError:
            raise ValueError("api_url must contain a valid port") from None
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                "api_url must be an HTTPS URL without embedded credentials or query parameters"
            )
        return value

    @field_validator("settings")
    @classmethod
    def validate_integration_settings(
        cls, value: IntegrationSettings
    ) -> IntegrationSettings:
        sensitive_terms = ("secret", "password", "token", "credential", "api_key")
        if any(
            key.lower() not in {"api_key_header", "api_key_scheme"}
            and any(term in key.lower() for term in sensitive_terms)
            for key in value
        ):
            raise ValueError(
                "Sensitive values must use the encrypted credential fields"
            )
        header_name = value.get("api_key_header", "Authorization")
        if not re.fullmatch(
            r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", str(header_name)
        ):
            raise ValueError("api_key_header is invalid")
        scheme = value.get("api_key_scheme", "Bearer")
        if scheme not in {"Bearer", "Token", "ApiKey", "none"}:
            raise ValueError("api_key_scheme must be Bearer, Token, ApiKey, or none")
        return value


class ApiIntegrationRead(BaseModel):
    integration_key: str
    display_name: str
    description: str
    api_url: str | None
    status: IntegrationStatus
    settings: IntegrationSettings
    last_tested_at: datetime | None
    last_error: str | None
    updated_at: datetime | None


class ApiIntegrationTestResult(BaseModel):
    status: Literal["connected", "failed"]
    message: str


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ]
    password: Password


class LoginRequest(BaseModel):
    email: EmailStr
    password: Annotated[str, Field(min_length=1, max_length=128)]


class UserRead(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    is_active: bool
    roles: list[str]


class TokenRead(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProjectCreate(BaseModel):
    name: ProjectName
    description: Annotated[str | None, Field(max_length=4000)] = None


class ProjectManagementCreate(ProjectCreate):
    project_manager_id: int | None = None
    start_date: date | None = None
    end_date: date | None = None
    budget: ProjectBudget | None = None
    status: ProjectStatus = "planning"

    @model_validator(mode="after")
    def validate_date_range(self) -> "ProjectManagementCreate":
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError("end_date must be on or after start_date")
        return self


class ProjectManagementUpdate(BaseModel):
    name: ProjectName | None = None
    description: Annotated[str | None, Field(max_length=4000)] = None
    project_manager_id: int | None = None
    start_date: date | None = None
    end_date: date | None = None
    budget: ProjectBudget | None = None
    status: ProjectStatus | None = None

    @model_validator(mode="after")
    def validate_fields(self) -> "ProjectManagementUpdate":
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("status cannot be null")
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError("end_date must be on or after start_date")
        return self


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    created_by_id: int
    project_manager_id: int | None
    start_date: date | None
    end_date: date | None
    budget: Decimal | None
    status: ProjectStatus


class SiteCreate(BaseModel):
    name: ProjectName
    location: Annotated[str | None, Field(max_length=255)] = None


class SiteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    name: str
    location: str | None
    created_by_id: int


class ProjectManagerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr


class ProjectManagementRead(ProjectRead):
    manager: ProjectManagerRead | None
    sites: list[SiteRead] = Field(default_factory=list)


class ProjectProgressCreate(BaseModel):
    progress_date: date
    planned_percent: ProgressPercent
    actual_percent: ProgressPercent
    work_description: WorkDescription
    completed_activities: Annotated[
        list[ActivityDescription], Field(max_length=50)
    ] = Field(default_factory=list)
    pending_activities: Annotated[
        list[ActivityDescription], Field(max_length=50)
    ] = Field(default_factory=list)


class ProgressAuthorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr


class ProjectProgressRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    created_by_id: int
    author: ProgressAuthorRead
    progress_date: date
    planned_percent: Decimal
    actual_percent: Decimal
    work_description: str
    completed_activities: list[str]
    pending_activities: list[str]
    recorded_at: datetime

    @field_serializer("recorded_at")
    def serialize_recorded_at(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class MediaSiteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class MediaUploaderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str


class ProjectMediaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    site_id: int
    site: MediaSiteRead
    uploaded_by_id: int
    uploader: MediaUploaderRead
    original_filename: str
    mime_type: str
    resource_type: Literal["image", "video"]
    file_size: int
    width: int | None
    height: int | None
    duration_seconds: float | None
    uploaded_at: datetime

    @field_serializer("uploaded_at")
    def serialize_uploaded_at(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class ImageAnalysisDetectionRead(BaseModel):
    label: str
    confidence: Annotated[float, Field(ge=0, le=1)]
    bounding_box: tuple[float, float, float, float] | None = None


class ProjectImageAnalysisRead(BaseModel):
    id: int
    media_id: int
    status: Literal["pending", "complete", "failed"]
    quality_status: Literal["acceptable", "review_required"]
    image_width: int
    image_height: int
    sharpness_score: float
    quality_warnings: list[str]
    model_name: str | None
    model_version: str | None
    results: list[ImageAnalysisDetectionRead]
    status_message: str
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


DefectSeverity = Literal["low", "medium", "high", "critical"]
DefectPriority = Literal["low", "medium", "high", "urgent"]
DefectStatus = Literal["open", "in_progress", "resolved", "closed"]
DefectReviewStatus = Literal["pending", "approved", "rejected"]


class DefectCreate(BaseModel):
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]
    severity: DefectSeverity
    priority: DefectPriority
    site_id: int | None = Field(default=None, gt=0)
    assigned_to_id: int | None = Field(default=None, gt=0)
    photo_media_ids: Annotated[list[int], Field(max_length=10)] = Field(
        default_factory=list
    )


class DefectUpdate(BaseModel):
    title: Annotated[
        str | None, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ] = None
    description: Annotated[
        str | None, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ] = None
    severity: DefectSeverity | None = None
    priority: DefectPriority | None = None
    status: DefectStatus | None = None
    assigned_to_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_changes(self) -> "DefectUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one defect field is required")
        for field in ("title", "description", "severity", "priority", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class DefectReviewUpdate(BaseModel):
    review_status: Literal["approved", "rejected"]
    review_note: Annotated[
        str | None, StringConstraints(strip_whitespace=True, max_length=2000)
    ] = None


class DefectPhotoAttach(BaseModel):
    media_id: int = Field(gt=0)


class DefectCommentCreate(BaseModel):
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]


class DefectUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str


class DefectPhotoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    media_id: int
    original_filename: str = Field(
        validation_alias=AliasPath("media", "original_filename")
    )
    attached_by_id: int
    attached_at: datetime

    @field_serializer("attached_at")
    def serialize_attached_at(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class DefectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    site_id: int | None
    title: str
    description: str
    severity: DefectSeverity
    priority: DefectPriority
    status: DefectStatus
    review_status: DefectReviewStatus
    review_note: str | None
    created_by_id: int
    creator: DefectUserRead
    assigned_to_id: int | None
    assignee: DefectUserRead | None
    reviewed_by_id: int | None
    reviewer: DefectUserRead | None
    reviewed_at: datetime | None
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime
    photos: list[DefectPhotoRead]

    @field_serializer("reviewed_at", "resolved_at", "created_at", "updated_at")
    def serialize_timestamps(self, value: datetime | None) -> str | None:
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class DefectCommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    defect_id: int
    author_id: int
    author: DefectUserRead
    body: str
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class DefectHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    defect_id: int
    actor_id: int
    actor: DefectUserRead
    event_type: str
    changes: dict[str, object]
    created_at: datetime

    @field_serializer("created_at")
    def serialize_created_at(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class ProjectParticipantRead(BaseModel):
    id: int
    full_name: str
    email: EmailStr


class DashboardProjectProgressRead(BaseModel):
    project_id: int
    project_name: str
    actual_percent: Decimal
    progress_date: date


class DashboardActivityRead(BaseModel):
    id: str
    event_type: str
    actor_name: str
    project_id: int
    project_name: str
    summary: str
    occurred_at: datetime

    @field_serializer("occurred_at")
    def serialize_occurred_at(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class DashboardStatsRead(BaseModel):
    total_projects: int
    active_projects: int
    total_sites: int
    open_defects: int
    high_priority_defects: int
    overall_progress_percent: float | None
    progress_projects: list[DashboardProjectProgressRead]
    recent_activity: list[DashboardActivityRead]
