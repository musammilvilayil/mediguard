"""All settings come from environment variables or the repo's .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_DIR / ".env", env_ignore_empty=True, extra="ignore"
    )

    app_env: Literal["development", "test", "production"] = "development"
    seed_demo_data: bool = True

    # Database. DATABASE_URL replaces the separate values, e.g. for SQLite tests.
    database_url: SecretStr | None = None
    db_host: str = "127.0.0.1"
    mysql_port: int = 3307
    mysql_database: str = "mediguard_db"
    # Holds only Alembic's version table, so mysql_database has exactly the six app tables.
    mysql_meta_database: str = "mediguard_meta"
    mysql_app_user: str = "mediguard_app"
    mysql_app_password: SecretStr = SecretStr("")
    mysql_migrator_user: str = "mediguard_migrator"
    mysql_migrator_password: SecretStr = SecretStr("")

    # Sign-in
    jwt_secret: SecretStr
    access_token_minutes: int = Field(default=60, gt=0)

    frontend_origin: str = "http://localhost:5173"

    # Uploads
    storage_dir: Path = BACKEND_DIR / "storage" / "uploads"
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    max_image_pixels: int = Field(default=50_000_000, gt=0)
    # Larger photos are shrunk to this before they are checked and stored.
    max_image_side: int = Field(default=4096, gt=0)

    # Image quality. How these were chosen: docs/QUALITY_THRESHOLDS.md
    quality_min_short_side: int = 480
    quality_min_sharpness: float = 0.09
    quality_min_brightness: float = 30.0
    quality_max_brightness: float = 225.0
    quality_min_contrast: float = 18.0
    quality_max_glare_ratio: float = 0.05

    @field_validator("jwt_secret")
    @classmethod
    def _secret_is_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters. Run: npm run setup")
        return value

    def _url(self, user: str, password: SecretStr) -> URL:
        if self.database_url is not None:
            return make_url(self.database_url.get_secret_value())
        return URL.create(
            "mysql+pymysql",
            username=user,
            password=password.get_secret_value(),
            host=self.db_host,
            port=self.mysql_port,
            database=self.mysql_database,
            query={"charset": "utf8mb4"},
        )

    @property
    def app_db_url(self) -> URL:
        """Account used by the API. It cannot change the schema."""
        return self._url(self.mysql_app_user, self.mysql_app_password)

    @property
    def migrator_db_url(self) -> URL:
        """Account used only by Alembic and the seed script."""
        return self._url(self.mysql_migrator_user, self.mysql_migrator_password)


@lru_cache
def get_settings() -> Settings:
    return Settings()
