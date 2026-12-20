"""All settings come from environment variables or the repo's .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent
MODEL_DIR = BACKEND_DIR / "model_weights"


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

    # Wrong passwords per email and address in 15 minutes, before signing in is paused.
    max_wrong_passwords: int = Field(default=10, gt=0)
    max_new_accounts_per_hour: int = Field(default=30, gt=0)

    frontend_origin: str = "http://localhost:5173"
    # True only when every request comes through a proxy that sets X-Real-IP itself.
    behind_proxy: bool = False

    # Uploads
    storage_dir: Path = BACKEND_DIR / "storage" / "uploads"
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    max_image_pixels: int = Field(default=50_000_000, gt=0)
    # Larger photos are shrunk to this before they are checked and stored.
    max_image_side: int = Field(default=4096, gt=0)
    max_checks_per_10_minutes: int = Field(default=30, gt=0)
    # Photos and the text read from them are deleted after this many days. 0 keeps them.
    retention_days: int = Field(default=90, ge=0)

    # Image quality. How these were chosen: docs/QUALITY_THRESHOLDS.md
    quality_min_short_side: int = 480
    quality_min_sharpness: float = 0.09
    quality_min_brightness: float = 30.0
    quality_max_brightness: float = 225.0
    quality_min_contrast: float = 18.0
    quality_max_glare_ratio: float = 0.05

    # Models. A missing file is fine: the check continues without it and says so.
    yolo_weights: Path = MODEL_DIR / "package_yolov8n.pt"
    yolo_generic_weights: Path = MODEL_DIR / "yolov8n.pt"
    yolo_min_confidence: float = Field(default=0.35, ge=0, le=1)
    cnn_arch: Literal["efficientnet_b0", "resnet50"] = "efficientnet_b0"
    cnn_weights: Path | None = None
    ocr_engine: Literal["rapidocr", "easyocr", "tesseract"] = "rapidocr"

    # How long an upload waits for its turn before it is asked to try again.
    processing_wait_seconds: float = Field(default=30, ge=0)

    # Decision rules
    # Text read with less confidence than this is never used as evidence.
    ocr_min_confidence: float = Field(default=0.80, ge=0, le=1)
    # 0 to 100. How close a name must be to a recorded one to be called a partial match.
    match_partial_score: float = Field(default=85, ge=0, le=100)
    # A CNN score at or above this stops a package from being called APPEARS_GENUINE.
    cnn_max_score: float = Field(default=0.50, ge=0, le=1)

    @field_validator("jwt_secret")
    @classmethod
    def _secret_is_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters. Run: npm run setup")
        return value

    @property
    def cnn_weights_path(self) -> Path:
        return self.cnn_weights or MODEL_DIR / f"{self.cnn_arch}.pt"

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
