import secrets

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "BuildVision AI API"
    environment: str = "development"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    database_url: str = (
        "mysql+pymysql://buildvision:replace-me@localhost:3306/buildvision"
    )
    jwt_secret_key: str = Field(
        default_factory=lambda: secrets.token_urlsafe(32), min_length=32
    )
    access_token_expire_minutes: int = Field(default=30, gt=0)
    cloudinary_cloud_name: str | None = None
    cloudinary_api_key: str | None = None
    cloudinary_api_secret: str | None = None
    integration_encryption_key: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
