"""The platform: medicine information, codes, prices, rare diseases and expert reviews.

Nothing is lost. There is no PHARMACIST role any more: those accounts become healthcare
professionals with "Pharmacist" as their designation, and their old checks and reports are marked
the same way. The activity log keeps the words it was written with.

MySQL changes the tables in place. SQLite cannot change a column, so there each table is
written again with the new columns and filled from the old one.
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

INNODB = {"mysql_engine": "InnoDB"}
OLD_ROLES = ("CONSUMER", "PHARMACIST", "HEALTHCARE_PROFESSIONAL", "ADMIN")
ROLES = ("CONSUMER", "HEALTHCARE_PROFESSIONAL", "ADMIN")
# table, column, and the name of its type
ROLE_COLUMNS = (
    ("users", "role", "user_role"),
    ("verifications", "actor_role", "actor_role"),
    ("flagged_reports", "reporter_role", "reporter_role"),
)
NEW_TABLES = (
    "active_ingredients",
    "data_sources",
    "data_sync_logs",
    "notifications",
    "medicine_availability_records",
    "medicine_country_status",
    "medicine_information",
    "medicine_ingredients",
    "medicine_price_records",
    "rare_disease_medicines",
    "medicine_interactions",
    "medicine_qr_codes",
    "expert_review_requests",
    "price_comparison_history",
    "qr_scan_history",
    "expert_review_activity",
    "expert_review_responses",
)


def _enum(*values: str, name: str) -> sa.Enum:
    return sa.Enum(*values, name=name, create_constraint=True)


def _created(name: str = "created_at") -> sa.Column:
    return sa.Column(name, sa.TIMESTAMP(), server_default=sa.func.current_timestamp())


def _new_role(column: str) -> str:
    return (
        f"CASE old.{column} WHEN 'PHARMACIST' THEN 'HEALTHCARE_PROFESSIONAL' ELSE old.{column} END"
    )


def _user_columns() -> list[sa.Column]:
    return [
        sa.Column("designation", sa.String(100)),
        sa.Column("organisation", sa.String(150)),
        sa.Column("registration_number", sa.String(60)),
        sa.Column(
            "approval_status",
            _enum("PENDING", "APPROVED", "REJECTED", name="approval_status"),
            nullable=False,
            server_default="APPROVED",
        ),
    ]


def _medicine_columns() -> list[sa.Column]:
    return [
        sa.Column("brand_name", sa.String(150)),
        sa.Column("route", sa.String(50)),
        sa.Column("release_type", sa.String(50)),
        sa.Column("therapeutic_category", sa.String(150)),
        sa.Column("formulation_key", sa.String(400)),
        sa.Column("source_id", sa.Integer()),
        sa.Column("source_url", sa.String(500)),
        sa.Column("source_reference", sa.String(255)),
        sa.Column("last_verified", sa.Date()),
        _created("updated_at"),
    ]


MEDICINE_INDEXES = {
    "ix_medicines_generic_name": ["generic_name"],
    "ix_medicines_brand_name": ["brand_name"],
    "ix_medicines_formulation_key": ["formulation_key"],
}


def upgrade() -> None:
    op.create_table(
        "active_ingredients",
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.CheckConstraint("name <> ''"),
        sa.PrimaryKeyConstraint("ingredient_id"),
        sa.UniqueConstraint("name"),
        **INNODB,
    )
    op.create_table(
        "data_sources",
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("publisher", sa.String(length=150)),
        sa.Column("url", sa.String(length=500)),
        sa.Column("licence", sa.String(length=150)),
        sa.Column("licence_url", sa.String(length=500)),
        sa.Column("usage_note", sa.String(length=500)),
        sa.Column("is_demo", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("imported_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.Column("last_synced_at", sa.TIMESTAMP(), nullable=True),
        sa.PrimaryKeyConstraint("source_id"),
        sa.UniqueConstraint("code"),
        **INNODB,
    )
    op.add_column("manufacturers", sa.Column("address", sa.String(300)))
    if op.get_bind().dialect.name == "sqlite":
        _rewrite_on_sqlite()
    else:
        _change_on_mysql()
    op.create_table(
        "data_sync_logs",
        sa.Column("sync_id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.Integer()),
        sa.Column("dataset", sa.String(length=50), nullable=False),
        sa.Column("file_name", sa.String(length=255)),
        sa.Column("imported_by", sa.Integer()),
        sa.Column(
            "status",
            sa.Enum("COMPLETED", "PARTIAL", "FAILED", name="sync_status", create_constraint=True),
            nullable=False,
        ),
        sa.Column("rows_added", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("rows_updated", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("rows_rejected", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("problems", sa.JSON(none_as_null=True)),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.ForeignKeyConstraint(["imported_by"], ["users.user_id"]),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.source_id"]),
        sa.PrimaryKeyConstraint("sync_id"),
        **INNODB,
    )
    op.create_index("ix_data_sync_logs_created_at", "data_sync_logs", ["created_at"])
    op.create_table(
        "notifications",
        sa.Column("notification_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("message", sa.String(length=500), nullable=False),
        sa.Column("link", sa.String(length=255)),
        sa.Column("is_read", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.Column("read_at", sa.TIMESTAMP(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
        sa.PrimaryKeyConstraint("notification_id"),
        **INNODB,
    )
    op.create_index(
        "ix_notifications_user_read", "notifications", ["user_id", "is_read", "created_at"]
    )
    op.create_table(
        "medicine_availability_records",
        sa.Column("availability_id", sa.Integer(), nullable=False),
        sa.Column("medicine_id", sa.Integer(), nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column(
            "supply_status",
            sa.Enum(
                "SUPPLY_CONFIRMED",
                "SUPPLY_NOT_CONFIRMED",
                "STATUS_UNKNOWN",
                name="supply_status",
                create_constraint=True,
            ),
            server_default="STATUS_UNKNOWN",
            nullable=False,
        ),
        sa.Column("distributor", sa.String(length=255)),
        sa.Column("distribution_notes", sa.String(length=500)),
        sa.Column("procurement", sa.String(length=500)),
        sa.Column("patient_support_url", sa.String(length=500)),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("source_url", sa.String(length=500)),
        sa.Column("last_verified", sa.Date()),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.medicine_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.source_id"]),
        sa.PrimaryKeyConstraint("availability_id"),
        sa.UniqueConstraint("medicine_id", "country_code"),
        **INNODB,
    )
    op.create_table(
        "medicine_country_status",
        sa.Column("status_id", sa.Integer(), nullable=False),
        sa.Column("medicine_id", sa.Integer(), nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("country_name", sa.String(length=80), nullable=False),
        sa.Column("product_name", sa.String(length=255)),
        sa.Column("manufacturer", sa.String(length=150)),
        sa.Column("authorisation_holder", sa.String(length=150)),
        sa.Column("regulator", sa.String(length=150)),
        sa.Column(
            "approval_status",
            sa.Enum(
                "APPROVED_IN_COUNTRY",
                "INVESTIGATIONAL",
                "NOT_APPROVED_IN_SOURCE",
                "STATUS_UNKNOWN",
                name="country_approval",
                create_constraint=True,
            ),
            server_default="STATUS_UNKNOWN",
            nullable=False,
        ),
        sa.Column("approval_date", sa.Date()),
        sa.Column("authorisation_number", sa.String(length=100)),
        sa.Column("approved_indication", sa.Text()),
        sa.Column(
            "orphan_status",
            sa.Enum(
                "ORPHAN_DESIGNATED", "STATUS_UNKNOWN", name="orphan_status", create_constraint=True
            ),
            server_default="STATUS_UNKNOWN",
            nullable=False,
        ),
        sa.Column("orphan_date", sa.Date()),
        sa.Column("orphan_designation", sa.Text()),
        sa.Column("orphan_url", sa.String(length=500)),
        sa.Column(
            "marketing_status",
            sa.Enum(
                "MARKETED",
                "DISCONTINUED",
                "STATUS_UNKNOWN",
                name="marketing_status",
                create_constraint=True,
            ),
            server_default="STATUS_UNKNOWN",
            nullable=False,
        ),
        sa.Column("official_url", sa.String(length=500)),
        sa.Column("remarks", sa.String(length=500)),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("last_verified", sa.Date()),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.medicine_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.source_id"]),
        sa.PrimaryKeyConstraint("status_id"),
        sa.UniqueConstraint("medicine_id", "country_code"),
        **INNODB,
    )
    op.create_index(
        "ix_medicine_country_status_country",
        "medicine_country_status",
        ["country_code", "approval_status"],
    )
    op.create_table(
        "medicine_information",
        sa.Column("information_id", sa.Integer(), nullable=False),
        sa.Column("medicine_id", sa.Integer()),
        sa.Column("ingredient_id", sa.Integer()),
        sa.Column(
            "basis",
            sa.Enum(
                "APPROVED_LABEL",
                "EDUCATIONAL",
                name="information_basis",
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("jurisdiction", sa.String(length=80)),
        sa.Column("classification", sa.String(length=100)),
        sa.Column("uses", sa.Text()),
        sa.Column("mechanism", sa.Text()),
        sa.Column("side_effects", sa.Text()),
        sa.Column("precautions", sa.Text()),
        sa.Column("contraindications", sa.Text()),
        sa.Column("storage", sa.Text()),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("source_url", sa.String(length=500)),
        sa.Column("source_reference", sa.String(length=255)),
        sa.Column("source_updated", sa.Date()),
        sa.Column("last_verified", sa.Date()),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.CheckConstraint("(medicine_id IS NULL) <> (ingredient_id IS NULL)"),
        sa.ForeignKeyConstraint(
            ["ingredient_id"], ["active_ingredients.ingredient_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.medicine_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.source_id"]),
        sa.PrimaryKeyConstraint("information_id"),
        **INNODB,
    )
    op.create_index("ix_medicine_information_ingredient", "medicine_information", ["ingredient_id"])
    op.create_index("ix_medicine_information_medicine", "medicine_information", ["medicine_id"])
    op.create_table(
        "medicine_ingredients",
        sa.Column("medicine_id", sa.Integer(), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column("strength", sa.String(length=50)),
        sa.Column("position", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.ForeignKeyConstraint(["ingredient_id"], ["active_ingredients.ingredient_id"]),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.medicine_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("medicine_id", "ingredient_id"),
        **INNODB,
    )
    op.create_index("ix_medicine_ingredients_ingredient", "medicine_ingredients", ["ingredient_id"])
    op.create_table(
        "medicine_price_records",
        sa.Column("price_id", sa.Integer(), nullable=False),
        sa.Column(
            "price_type",
            sa.Enum("MRP", "CEILING_PRICE", name="price_type", create_constraint=True),
            nullable=False,
        ),
        sa.Column("medicine_id", sa.Integer()),
        sa.Column("formulation_key", sa.String(length=400)),
        sa.Column("amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="INR", nullable=False),
        sa.Column("pack_size", sa.String(length=50)),
        sa.Column("units_per_pack", sa.Numeric(precision=8, scale=2)),
        sa.Column("unit_name", sa.String(length=30)),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("source_url", sa.String(length=500)),
        sa.Column("source_reference", sa.String(length=255)),
        sa.Column("effective_date", sa.Date()),
        sa.Column("valid_until", sa.Date()),
        sa.Column("last_verified", sa.Date()),
        sa.Column("is_current", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.CheckConstraint(
            "(price_type = 'MRP' AND medicine_id IS NOT NULL)"
            " OR (price_type = 'CEILING_PRICE' AND formulation_key IS NOT NULL)"
        ),
        sa.CheckConstraint("amount > 0"),
        sa.CheckConstraint("units_per_pack IS NULL OR units_per_pack > 0"),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.medicine_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.source_id"]),
        sa.PrimaryKeyConstraint("price_id"),
        **INNODB,
    )
    op.create_index(
        "ix_medicine_price_records_formulation",
        "medicine_price_records",
        ["formulation_key", "price_type"],
    )
    op.create_index(
        "ix_medicine_price_records_medicine",
        "medicine_price_records",
        ["medicine_id", "is_current"],
    )
    op.create_table(
        "rare_disease_medicines",
        sa.Column("rare_id", sa.Integer(), nullable=False),
        sa.Column("medicine_id", sa.Integer(), nullable=False),
        sa.Column("associated_diseases", sa.Text(), nullable=False),
        sa.Column("other_brands", sa.String(length=255)),
        sa.Column("atc_code", sa.String(length=20)),
        sa.Column("is_listed", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("source_url", sa.String(length=500)),
        sa.Column("last_verified", sa.Date()),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.medicine_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.source_id"]),
        sa.PrimaryKeyConstraint("rare_id"),
        sa.UniqueConstraint("medicine_id"),
        **INNODB,
    )
    op.create_table(
        "medicine_interactions",
        sa.Column("interaction_id", sa.Integer(), nullable=False),
        sa.Column("information_id", sa.Integer(), nullable=False),
        sa.Column("interacts_with", sa.String(length=150)),
        sa.Column("description", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["information_id"], ["medicine_information.information_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("interaction_id"),
        **INNODB,
    )
    op.create_index(
        "ix_medicine_interactions_information", "medicine_interactions", ["information_id"]
    )
    op.create_table(
        "medicine_qr_codes",
        sa.Column("qr_id", sa.Integer(), nullable=False),
        sa.Column("medicine_id", sa.Integer(), nullable=False),
        sa.Column("batch_id", sa.Integer()),
        sa.Column("gtin", sa.String(length=14)),
        sa.Column("serial_number", sa.String(length=50)),
        sa.Column("code_text", sa.String(length=500)),
        sa.Column("code_key", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("note", sa.String(length=255)),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.CheckConstraint("gtin IS NOT NULL OR code_text IS NOT NULL"),
        sa.ForeignKeyConstraint(["batch_id"], ["medicine_batches.batch_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.medicine_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("qr_id"),
        sa.UniqueConstraint("code_key"),
        **INNODB,
    )
    op.create_index("ix_medicine_qr_codes_gtin", "medicine_qr_codes", ["gtin"])
    op.create_table(
        "expert_review_requests",
        sa.Column("request_id", sa.Integer(), nullable=False),
        sa.Column("review_number", sa.String(length=20)),
        sa.Column("verification_id", sa.Integer(), nullable=False),
        sa.Column("consumer_id", sa.Integer(), nullable=False),
        sa.Column("professional_id", sa.Integer()),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "ASSIGNED",
                "IN_REVIEW",
                "RESPONSE_SENT",
                "CLOSED",
                name="expert_review_status",
                create_constraint=True,
            ),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("ai_report", sa.JSON(), nullable=False),
        sa.Column("consumer_message", sa.String(length=1000)),
        sa.Column("submitted_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.Column("assigned_at", sa.TIMESTAMP(), nullable=True),
        sa.Column("started_at", sa.TIMESTAMP(), nullable=True),
        sa.Column("responded_at", sa.TIMESTAMP(), nullable=True),
        sa.Column("closed_at", sa.TIMESTAMP(), nullable=True),
        sa.ForeignKeyConstraint(["consumer_id"], ["users.user_id"]),
        sa.ForeignKeyConstraint(["professional_id"], ["users.user_id"]),
        sa.ForeignKeyConstraint(["verification_id"], ["verifications.verification_id"]),
        sa.PrimaryKeyConstraint("request_id"),
        sa.UniqueConstraint("review_number"),
        sa.UniqueConstraint("verification_id"),
        **INNODB,
    )
    op.create_index(
        "ix_expert_review_requests_consumer",
        "expert_review_requests",
        ["consumer_id", "submitted_at"],
    )
    op.create_index(
        "ix_expert_review_requests_professional",
        "expert_review_requests",
        ["professional_id", "status"],
    )
    op.create_index(
        "ix_expert_review_requests_status", "expert_review_requests", ["status", "submitted_at"]
    )
    op.create_table(
        "price_comparison_history",
        sa.Column("comparison_id", sa.Integer(), nullable=False),
        sa.Column("verification_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer()),
        sa.Column("medicine_id", sa.Integer()),
        sa.Column("products_shown", sa.Integer(), nullable=False),
        sa.Column("lowest_unit_price", sa.Numeric(precision=12, scale=4)),
        sa.Column("highest_unit_price", sa.Numeric(precision=12, scale=4)),
        sa.Column("compared_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.medicine_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
        sa.ForeignKeyConstraint(["verification_id"], ["verifications.verification_id"]),
        sa.PrimaryKeyConstraint("comparison_id"),
        **INNODB,
    )
    op.create_index("ix_price_comparison_history_date", "price_comparison_history", ["compared_at"])
    op.create_table(
        "qr_scan_history",
        sa.Column("scan_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer()),
        sa.Column("qr_id", sa.Integer()),
        sa.Column("medicine_id", sa.Integer()),
        sa.Column("content", sa.String(length=500)),
        sa.Column("content_format", sa.String(length=30), nullable=False),
        sa.Column("gtin", sa.String(length=14)),
        sa.Column("batch_number", sa.String(length=100)),
        sa.Column("serial_number", sa.String(length=50)),
        sa.Column("expiry_date", sa.Date()),
        sa.Column(
            "scan_status",
            sa.Enum(
                "VERIFIED_INFORMATION",
                "UNREGISTERED_CODE",
                "INFORMATION_MISMATCH",
                "UNABLE_TO_VERIFY",
                name="scan_status",
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("reasons", sa.JSON(none_as_null=True)),
        sa.Column(
            "review_status",
            sa.Enum(
                "NOT_NEEDED",
                "PENDING",
                "UNDER_REVIEW",
                "RESOLVED",
                "DISMISSED",
                name="scan_review",
                create_constraint=True,
            ),
            server_default="NOT_NEEDED",
            nullable=False,
        ),
        sa.Column("discrepancy_note", sa.Text()),
        sa.Column("reported_by", sa.Integer()),
        sa.Column("admin_remarks", sa.Text()),
        sa.Column("reviewed_by", sa.Integer()),
        sa.Column("reviewed_at", sa.TIMESTAMP(), nullable=True),
        sa.Column("scanned_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.medicine_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["qr_id"], ["medicine_qr_codes.qr_id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reported_by"], ["users.user_id"]),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.user_id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.user_id"]),
        sa.PrimaryKeyConstraint("scan_id"),
        **INNODB,
    )
    op.create_index("ix_qr_scan_history_review", "qr_scan_history", ["review_status", "scanned_at"])
    op.create_index(
        "ix_qr_scan_history_status_date", "qr_scan_history", ["scan_status", "scanned_at"]
    )
    op.create_index("ix_qr_scan_history_user", "qr_scan_history", ["user_id", "scanned_at"])
    op.create_table(
        "expert_review_activity",
        sa.Column("activity_id", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer()),
        sa.Column("action", sa.String(length=50), nullable=False),
        sa.Column("from_status", sa.String(length=20)),
        sa.Column("to_status", sa.String(length=20)),
        sa.Column("note", sa.String(length=500)),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.ForeignKeyConstraint(["actor_id"], ["users.user_id"]),
        sa.ForeignKeyConstraint(["request_id"], ["expert_review_requests.request_id"]),
        sa.PrimaryKeyConstraint("activity_id"),
        **INNODB,
    )
    op.create_index(
        "ix_expert_review_activity_request", "expert_review_activity", ["request_id", "created_at"]
    )
    op.create_table(
        "expert_review_responses",
        sa.Column("response_id", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.Integer(), nullable=False),
        sa.Column("professional_id", sa.Integer(), nullable=False),
        sa.Column("professional_name", sa.String(length=100), nullable=False),
        sa.Column("professional_designation", sa.String(length=100)),
        sa.Column("package_observations", sa.Text()),
        sa.Column("identified_discrepancies", sa.Text()),
        sa.Column("professional_assessment", sa.Text()),
        sa.Column("recommendations", sa.Text()),
        sa.Column("additional_remarks", sa.Text()),
        sa.Column("sent_at", sa.TIMESTAMP(), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.ForeignKeyConstraint(["professional_id"], ["users.user_id"]),
        sa.ForeignKeyConstraint(["request_id"], ["expert_review_requests.request_id"]),
        sa.PrimaryKeyConstraint("response_id"),
        sa.UniqueConstraint("request_id"),
        **INNODB,
    )


def _change_on_mysql() -> None:
    for column in _user_columns():
        op.add_column("users", column)
    op.execute("UPDATE users SET designation = 'Pharmacist' WHERE role = 'PHARMACIST'")
    for table, column, kind in ROLE_COLUMNS:
        op.execute(
            f"UPDATE {table} SET {column} = 'HEALTHCARE_PROFESSIONAL'"  # noqa: S608
            f" WHERE {column} = 'PHARMACIST'"
        )
        op.alter_column(
            table,
            column,
            existing_type=_enum(*OLD_ROLES, name=kind),
            type_=_enum(*ROLES, name=kind),
            existing_nullable=False,
        )
    for column in _medicine_columns():
        op.add_column("medicines", column)
    for name, columns in MEDICINE_INDEXES.items():
        op.create_index(name, "medicines", columns)
    op.create_foreign_key(None, "medicines", "data_sources", ["source_id"], ["source_id"])
    op.add_column("verifications", sa.Column("medicine_id", sa.Integer()))
    op.create_foreign_key(None, "verifications", "medicines", ["medicine_id"], ["medicine_id"])


def _rewrite_on_sqlite() -> None:
    _rewrite(
        "users",
        [
            sa.Column("user_id", sa.Integer(), primary_key=True),
            sa.Column("full_name", sa.String(100), nullable=False),
            sa.Column("email", sa.String(150), nullable=False, unique=True),
            sa.Column("password_hash", sa.String(255), nullable=False),
            sa.Column("role", _enum(*ROLES, name="user_role"), nullable=False),
            sa.Column("phone", sa.String(20)),
            *_user_columns(),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            _created(),
        ],
        new={
            "role": _new_role("role"),
            "designation": "CASE old.role WHEN 'PHARMACIST' THEN 'Pharmacist' END",
            "organisation": "NULL",
            "registration_number": "NULL",
            "approval_status": "'APPROVED'",
        },
    )
    _rewrite(
        "medicines",
        [
            sa.Column("medicine_id", sa.Integer(), primary_key=True),
            sa.Column("medicine_name", sa.String(150), nullable=False),
            sa.Column("generic_name", sa.String(150)),
            sa.Column(
                "manufacturer_id",
                sa.Integer(),
                sa.ForeignKey("manufacturers.manufacturer_id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column("dosage_form", sa.String(50)),
            sa.Column("strength", sa.String(50)),
            *_medicine_columns(),
            _created(),
            sa.ForeignKeyConstraint(["source_id"], ["data_sources.source_id"]),
        ],
        new=dict.fromkeys((column.name for column in _medicine_columns()), "NULL")
        | {"updated_at": "old.created_at"},
        indexes={"ix_medicines_medicine_name": ["medicine_name"], **MEDICINE_INDEXES},
    )
    _rewrite(
        "verifications",
        [
            sa.Column("verification_id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id")),
            sa.Column("actor_role", _enum(*ROLES, name="actor_role"), nullable=False),
            sa.Column("batch_id", sa.Integer(), sa.ForeignKey("medicine_batches.batch_id")),
            sa.Column("medicine_id", sa.Integer(), sa.ForeignKey("medicines.medicine_id")),
            sa.Column("image_path", sa.String(255), nullable=False),
            sa.Column(
                "verification_status",
                _enum(
                    "APPEARS_GENUINE", "SUSPICIOUS", "UNABLE_TO_VERIFY", name="verification_status"
                ),
                nullable=False,
            ),
            _created("verification_date"),
            sa.CheckConstraint("user_id IS NOT NULL OR actor_role = 'CONSUMER'"),
        ],
        new={"actor_role": _new_role("actor_role"), "medicine_id": "NULL"},
        indexes={
            "ix_verifications_user_date": ["user_id", "verification_date"],
            "ix_verifications_status_date": ["verification_status", "verification_date"],
        },
    )
    _rewrite(
        "flagged_reports",
        [
            sa.Column("report_id", sa.Integer(), primary_key=True),
            sa.Column(
                "verification_id",
                sa.Integer(),
                sa.ForeignKey("verifications.verification_id"),
                nullable=False,
            ),
            sa.Column("reported_by", sa.Integer(), sa.ForeignKey("users.user_id")),
            sa.Column("reporter_role", _enum(*ROLES, name="reporter_role"), nullable=False),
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
            sa.CheckConstraint("reported_by IS NOT NULL OR reporter_role = 'CONSUMER'"),
        ],
        new={"reporter_role": _new_role("reporter_role")},
        indexes={"ix_flagged_reports_status_date": ["review_status", "reported_at"]},
    )


def _rewrite(
    table: str,
    definition: list,
    *,
    new: dict[str, str],
    indexes: dict[str, list[str]] | None = None,
) -> None:
    """`new` says how to fill each column that is new or changes."""
    op.create_table(f"{table}_new", *definition)
    names = [item.name for item in definition if isinstance(item, sa.Column)]
    values = [new.get(name, f"old.{name}") for name in names]
    op.execute(
        f"INSERT INTO {table}_new ({', '.join(names)})"  # noqa: S608 (names from this file)
        f" SELECT {', '.join(values)} FROM {table} old"
    )
    op.drop_table(table)
    op.rename_table(f"{table}_new", table)
    for name, columns in (indexes or {}).items():
        op.create_index(name, table, columns)


def downgrade() -> None:
    """Back to nine tables. Former pharmacists stay healthcare professionals."""
    if op.get_bind().dialect.name == "sqlite":
        raise RuntimeError("SQLite cannot go back. Use a copy of the file from before the upgrade.")
    _drop_foreign_key("verifications", "medicine_id")
    op.drop_column("verifications", "medicine_id")
    _drop_foreign_key("medicines", "source_id")
    for table in reversed(NEW_TABLES):
        op.drop_table(table)
    for name in MEDICINE_INDEXES:
        op.drop_index(name, "medicines")
    for column in _medicine_columns():
        op.drop_column("medicines", column.name)
    op.drop_column("manufacturers", "address")
    for table, column, kind in ROLE_COLUMNS:
        op.alter_column(
            table,
            column,
            existing_type=_enum(*ROLES, name=kind),
            type_=_enum(*OLD_ROLES, name=kind),
            existing_nullable=False,
        )
    for column in _user_columns():
        op.drop_column("users", column.name)


def _drop_foreign_key(table: str, column: str) -> None:
    """MySQL names constraints itself, so the name is looked up before it is dropped."""
    for key in sa.inspect(op.get_bind()).get_foreign_keys(table):
        if key["constrained_columns"] == [column]:
            op.drop_constraint(key["name"], table, type_="foreignkey")
