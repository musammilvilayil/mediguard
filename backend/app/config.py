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
        # .env wins over config.txt, and the real environment wins over both.
        env_file=(REPO_DIR / "config.txt", REPO_DIR / ".env"),
        env_ignore_empty=True,
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    seed_demo_data: bool = True

    # Database. DATABASE_URL replaces the separate values, e.g. for SQLite tests.
    database_url: SecretStr | None = None
    db_host: str = "127.0.0.1"
    mysql_port: int = 3307
    mysql_database: str = "mediguard_db"
    # Holds only Alembic's version table, so mysql_database has exactly the tables of the app.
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
    # Without an account people are counted by address, which several may share.
    max_anonymous_checks_per_10_minutes: int = Field(default=15, gt=0)
    # How long somebody without an account can open the result of their own check.
    check_pass_hours: int = Field(default=24, gt=0)
    max_anonymous_reports_per_hour: int = Field(default=10, gt=0)
    # Suggestions while typing count too.
    max_searches_per_minute: int = Field(default=120, gt=0)
    max_scans_per_10_minutes: int = Field(default=60, gt=0)
    # Records that nobody compared with their source for this many days are listed for the admin.
    outdated_after_days: int = Field(default=180, gt=0)
    # Photos and the text read from them are deleted after this many days. 0 keeps them.
    retention_days: int = Field(default=90, ge=0)

    # Image quality. What each one does: docs/QUALITY_THRESHOLDS.md
    # Below these two a photo is refused.
    quality_min_side: int = 120
    quality_min_contrast: float = 8.0
    # The others lower the score and are shown as a problem.
    quality_low_side: int = 180
    quality_blurry: float = 25.0
    quality_soft: float = 60.0
    quality_dark: float = 45.0
    quality_bright: float = 235.0
    quality_glare: float = 0.28
    quality_low_contrast: float = 18.0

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
    # 0 to 100. How close a name must be to a recorded one to be called a possible misspelling.
    match_partial_score: float = Field(default=80, ge=0, le=100)
    # From this reading confidence on, a misspelled name counts as printed that way. It then
    # disagrees with the record, if the batch number belongs to the medicine with the right name.
    name_sure_confidence: float = Field(default=0.98, ge=0, le=1)
    # The same for the manufacturer, after leaving out words such as "Pharma" and "Ltd".
    maker_same_score: float = Field(default=95, ge=0, le=100)
    maker_partial_score: float = Field(default=75, ge=0, le=100)
    # A CNN score at or above this stops a package from being called APPEARS_GENUINE.
    cnn_max_score: float = Field(default=0.50, ge=0, le=1)

    # Optional second opinion by Google Gemini. Without a key nothing is sent anywhere.
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.8-flash"
    gemini_timeout_seconds: float = Field(default=12, gt=0)
    # How much Gemini's opinion counts in the visual score. It never decides a result alone.
    gemini_weight: float = Field(default=0.5, ge=0, le=1)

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
