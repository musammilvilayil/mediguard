"""Create the six MediGuard tables."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

INNODB = {"mysql_engine": "InnoDB"}


def _created(name: str = "created_at") -> sa.Column:
    return sa.Column(name, sa.TIMESTAMP(), server_default=sa.func.current_timestamp())


def _enum(*values: str, name: str) -> sa.Enum:
    """ENUM on MySQL. SQLite has no such type, so there it becomes text with a CHECK."""
    return sa.Enum(*values, name=name, create_constraint=True)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("user_id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(150), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column(
            "role",
            _enum("CONSUMER", "PHARMACIST", "HEALTHCARE_PROFESSIONAL", "ADMIN", name="user_role"),
            nullable=False,
        ),
        sa.Column("phone", sa.String(20)),
        _created(),
        **INNODB,
    )
    op.create_table(
        "medicines",
        sa.Column("medicine_id", sa.Integer(), primary_key=True),
        sa.Column("medicine_name", sa.String(150), nullable=False),
        sa.Column("generic_name", sa.String(150)),
        sa.Column("manufacturer", sa.String(150), nullable=False),
        sa.Column("dosage_form", sa.String(50)),
        sa.Column("strength", sa.String(50)),
        _created(),
        sa.Index("ix_medicines_medicine_name", "medicine_name"),
        **INNODB,
    )
    op.create_table(
        "medicine_batches",
        sa.Column("batch_id", sa.Integer(), primary_key=True),
        sa.Column(
            "medicine_id", sa.Integer(), sa.ForeignKey("medicines.medicine_id"), nullable=False
        ),
        sa.Column("batch_number", sa.String(100), nullable=False),
        sa.Column("manufacturing_date", sa.Date()),
        sa.Column("expiry_date", sa.Date()),
        sa.Column("reference_code", sa.String(150)),
        _created(),
        sa.UniqueConstraint("medicine_id", "batch_number"),
        sa.CheckConstraint(
            "manufacturing_date IS NULL OR expiry_date IS NULL OR expiry_date >= manufacturing_date"
        ),
        sa.Index("ix_medicine_batches_batch_number", "batch_number"),
        **INNODB,
    )
    op.create_table(
        "verifications",
        sa.Column("verification_id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("batch_id", sa.Integer(), sa.ForeignKey("medicine_batches.batch_id")),
        sa.Column("image_path", sa.String(255), nullable=False),
        sa.Column(
            "verification_status",
            _enum("APPEARS_GENUINE", "SUSPICIOUS", "UNABLE_TO_VERIFY", name="verification_status"),
            nullable=False,
        ),
        _created("verification_date"),
        sa.Index("ix_verifications_user_date", "user_id", "verification_date"),
        sa.Index("ix_verifications_status_date", "verification_status", "verification_date"),
        **INNODB,
    )
    op.create_table(
        "verification_details",
        sa.Column("detail_id", sa.Integer(), primary_key=True),
        sa.Column(
            "verification_id",
            sa.Integer(),
            sa.ForeignKey("verifications.verification_id"),
            nullable=False,
            unique=True,
        ),
        sa.Column("ocr_medicine_name", sa.String(150)),
        sa.Column("ocr_batch_number", sa.String(100)),
        sa.Column("ocr_manufacturing_date", sa.Date()),
        sa.Column("ocr_expiry_date", sa.Date()),
        sa.Column("yolo_detected", sa.Boolean(), nullable=False),
        sa.Column("cnn_score", sa.Numeric(5, 4)),
        sa.Column("database_match", sa.Boolean()),
        sa.Column("ai_analysis", sa.Text()),
        **INNODB,
    )
    op.create_table(
        "flagged_reports",
        sa.Column("report_id", sa.Integer(), primary_key=True),
        sa.Column(
            "verification_id",
            sa.Integer(),
            sa.ForeignKey("verifications.verification_id"),
            nullable=False,
        ),
        sa.Column("reported_by", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.user_id")),
        sa.Column("report_reason", sa.Text(), nullable=False),
        sa.Column(
            "review_status",
            _enum("PENDING", "UNDER_REVIEW", "RESOLVED", "DISMISSED", name="review_status"),
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column("admin_remarks", sa.Text()),
        _created("reported_at"),
        sa.Column("reviewed_at", sa.TIMESTAMP(), nullable=True),
        sa.Index("ix_flagged_reports_status_date", "review_status", "reported_at"),
        **INNODB,
    )


def downgrade() -> None:
    for table in (
        "flagged_reports",
        "verification_details",
        "verifications",
        "medicine_batches",
        "medicines",
        "users",
    ):
        op.drop_table(table)
