"""Nine tables: manufacturers, findings and audit events, and checks without an account.

Nothing is lost. Manufacturer names move into their own table, and each old check and report
gets the role that its owner has now.

MySQL changes the tables in place. SQLite cannot change a column, so there each table is
written again with the new columns and filled from the old one.
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

INNODB = {"mysql_engine": "InnoDB"}
ROLES = ("CONSUMER", "PHARMACIST", "HEALTHCARE_PROFESSIONAL", "ADMIN")
ANONYMOUS_CHECK = "user_id IS NOT NULL OR actor_role = 'CONSUMER'"
ANONYMOUS_REPORT = "reported_by IS NOT NULL OR reporter_role = 'CONSUMER'"
QUALITY_RANGE = "quality_score IS NULL OR quality_score BETWEEN 0 AND 100"
CONFIDENCE_RANGE = "confidence IS NULL OR confidence BETWEEN 0 AND 100"


def _created(name: str = "created_at") -> sa.Column:
    return sa.Column(name, sa.TIMESTAMP(), server_default=sa.func.current_timestamp())


def _enum(*values: str, name: str) -> sa.Enum:
    return sa.Enum(*values, name=name, create_constraint=True)


def _user(name: str) -> sa.Column:
    return sa.Column(name, sa.Integer(), sa.ForeignKey("users.user_id"))


def _new_details() -> list[sa.Column]:
    return [
        sa.Column("ocr_composition", sa.String(150)),
        sa.Column("ocr_manufacturer", sa.String(150)),
        sa.Column("qr_payload", sa.String(250)),
        sa.Column("fields_edited_by_user", sa.JSON()),
        sa.Column("quality_score", sa.Integer()),
        sa.Column("confidence", sa.Integer()),
        sa.Column("professional_notes", sa.Text()),
        sa.Column("notes_by", sa.Integer()),
        sa.Column("notes_at", sa.TIMESTAMP(), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "manufacturers",
        sa.Column("manufacturer_id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False, unique=True),
        sa.Column("country", sa.String(80)),
        _created(),
        sa.CheckConstraint("name <> ''"),
        **INNODB,
    )
    op.execute("INSERT INTO manufacturers (name) SELECT DISTINCT TRIM(manufacturer) FROM medicines")
    op.add_column(
        "users",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
    )
    if op.get_bind().dialect.name == "sqlite":
        _rewrite_on_sqlite()
    else:
        _change_on_mysql()
    op.create_table(
        "verification_findings",
        sa.Column("finding_id", sa.Integer(), primary_key=True),
        sa.Column(
            "detail_id",
            sa.Integer(),
            sa.ForeignKey("verification_details.detail_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("description", sa.String(500), nullable=False),
        sa.CheckConstraint("kind IN ('ISSUE','EVIDENCE')"),
        **INNODB,
    )
    op.create_table(
        "audit_events",
        sa.Column("event_id", sa.Integer(), primary_key=True),
        _user("actor_user_id"),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("event_data", sa.JSON()),
        _created(),
        sa.Index("ix_audit_events_created_at", "created_at"),
        sa.Index("ix_audit_events_type_date", "event_type", "created_at"),
        sa.CheckConstraint("event_type <> ''"),
        **INNODB,
    )


def _change_on_mysql() -> None:
    op.add_column("medicines", sa.Column("manufacturer_id", sa.Integer()))
    op.execute(
        "UPDATE medicines SET manufacturer_id = (SELECT m.manufacturer_id FROM manufacturers m"
        " WHERE m.name = TRIM(medicines.manufacturer))"
    )
    op.alter_column("medicines", "manufacturer_id", existing_type=sa.Integer(), nullable=False)
    op.create_foreign_key(
        None,
        "medicines",
        "manufacturers",
        ["manufacturer_id"],
        ["manufacturer_id"],
        ondelete="RESTRICT",
    )
    op.drop_column("medicines", "manufacturer")

    _add_role_on_mysql("verifications", "actor_role", "user_id")
    op.alter_column("verifications", "user_id", existing_type=sa.Integer(), nullable=True)
    op.create_check_constraint(None, "verifications", ANONYMOUS_CHECK)

    _add_role_on_mysql("flagged_reports", "reporter_role", "reported_by")
    op.alter_column("flagged_reports", "reported_by", existing_type=sa.Integer(), nullable=True)
    op.create_check_constraint(None, "flagged_reports", ANONYMOUS_REPORT)

    for column in _new_details():
        op.add_column("verification_details", column)
    op.create_foreign_key(None, "verification_details", "users", ["notes_by"], ["user_id"])
    op.create_check_constraint(None, "verification_details", QUALITY_RANGE)
    op.create_check_constraint(None, "verification_details", CONFIDENCE_RANGE)


def _add_role_on_mysql(table: str, column: str, owner: str) -> None:
    kind = _enum(*ROLES, name=column)
    op.add_column(table, sa.Column(column, kind))
    op.execute(
        f"UPDATE {table} SET {column} ="  # noqa: S608 (names from this file)
        f" (SELECT u.role FROM users u WHERE u.user_id = {table}.{owner})"
    )
    op.alter_column(table, column, existing_type=kind, nullable=False)


def _rewrite_on_sqlite() -> None:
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
            _created(),
        ],
        new={
            "manufacturer_id": "(SELECT m.manufacturer_id FROM manufacturers m"
            " WHERE m.name = TRIM(old.manufacturer))"
        },
        indexes={"ix_medicines_medicine_name": ["medicine_name"]},
    )
    _rewrite(
        "verifications",
        [
            sa.Column("verification_id", sa.Integer(), primary_key=True),
            _user("user_id"),
            sa.Column("actor_role", _enum(*ROLES, name="actor_role"), nullable=False),
            sa.Column("batch_id", sa.Integer(), sa.ForeignKey("medicine_batches.batch_id")),
            sa.Column("image_path", sa.String(255), nullable=False),
            sa.Column(
                "verification_status",
                _enum(
                    "APPEARS_GENUINE", "SUSPICIOUS", "UNABLE_TO_VERIFY", name="verification_status"
                ),
                nullable=False,
            ),
            _created("verification_date"),
            sa.CheckConstraint(ANONYMOUS_CHECK),
        ],
        new={"actor_role": "(SELECT u.role FROM users u WHERE u.user_id = old.user_id)"},
        indexes={
            "ix_verifications_user_date": ["user_id", "verification_date"],
            "ix_verifications_status_date": ["verification_status", "verification_date"],
        },
    )
    _rewrite(
        "verification_details",
        [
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
            *_new_details(),
            sa.ForeignKeyConstraint(["notes_by"], ["users.user_id"]),
            sa.CheckConstraint(QUALITY_RANGE),
            sa.CheckConstraint(CONFIDENCE_RANGE),
        ],
        new=dict.fromkeys((column.name for column in _new_details()), "NULL"),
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
            _user("reported_by"),
            sa.Column("reporter_role", _enum(*ROLES, name="reporter_role"), nullable=False),
            _user("reviewed_by"),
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
            sa.CheckConstraint(ANONYMOUS_REPORT),
        ],
        new={"reporter_role": "(SELECT u.role FROM users u WHERE u.user_id = old.reported_by)"},
        indexes={"ix_flagged_reports_status_date": ["review_status", "reported_at"]},
    )


def _rewrite(
    table: str,
    definition: list,
    *,
    new: dict[str, str],
    indexes: dict[str, list[str]] | None = None,
) -> None:
    """`new` says how to fill each column that the old table does not have."""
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
    """Back to six tables. Findings, notes and audit events have no place there."""
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        raise RuntimeError("SQLite cannot go back. Use a copy of the file from before the upgrade.")
    anonymous = bind.scalar(sa.text("SELECT COUNT(*) FROM verifications WHERE user_id IS NULL"))
    if anonymous:
        raise RuntimeError(f"{anonymous} checks have no account, which the old tables require.")

    op.drop_table("audit_events")
    op.drop_table("verification_findings")
    _drop_generated("verification_details", ["notes_by"])
    for column in _new_details():
        op.drop_column("verification_details", column.name)

    _drop_generated("flagged_reports")
    op.drop_column("flagged_reports", "reporter_role")
    op.alter_column("flagged_reports", "reported_by", existing_type=sa.Integer(), nullable=False)
    _drop_generated("verifications")
    op.drop_column("verifications", "actor_role")
    op.alter_column("verifications", "user_id", existing_type=sa.Integer(), nullable=False)

    op.add_column("medicines", sa.Column("manufacturer", sa.String(150)))
    op.execute(
        "UPDATE medicines SET manufacturer = (SELECT m.name FROM manufacturers m"
        " WHERE m.manufacturer_id = medicines.manufacturer_id)"
    )
    op.alter_column("medicines", "manufacturer", existing_type=sa.String(150), nullable=False)
    _drop_generated("medicines", ["manufacturer_id"])
    op.drop_column("medicines", "manufacturer_id")
    op.drop_column("users", "is_active")
    op.drop_table("manufacturers")


def _drop_generated(table: str, foreign_key: list[str] | None = None) -> None:
    """MySQL names constraints itself, so they are looked up before they are dropped."""
    inspector = sa.inspect(op.get_bind())
    for key in inspector.get_foreign_keys(table):
        if key["constrained_columns"] == foreign_key:
            op.drop_constraint(key["name"], table, type_="foreignkey")
    for check in inspector.get_check_constraints(table):
        op.drop_constraint(check["name"], table, type_="check")
