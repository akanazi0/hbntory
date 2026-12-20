import os

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    database_url: str
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    product_api_url: str = "http://localhost:5001"
    product_api_prefix: str = "/api/v1"
    ADMIN_PASSWORD: str | None = None
    USER_PASSWORD: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

if settings.database_url.startswith("postgres://"):
    settings.database_url = settings.database_url.replace("postgres://", "postgresql://", 1)

if os.getenv("HBNTORY_REQUIRE_POSTGRES") == "1":
    error = "Set DATABASE_URL to the deployed PostgreSQL URL in backoffice/.env."
    try:
        url = make_url(settings.database_url)
    except ArgumentError:
        raise RuntimeError(error) from None
    if url.get_backend_name() != "postgresql" or not url.host:
        raise RuntimeError(error)
