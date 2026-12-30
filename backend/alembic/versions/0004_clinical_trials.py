"""Clinical trials of the rare-disease medicines, and the product website of the manufacturer.

Only adds a table and an empty column, so nothing that is stored changes.
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

STATUSES = (
    "RECRUITING",
    "NOT_YET_RECRUITING",
    "ACTIVE_NOT_RECRUITING",
    "ENROLLING_BY_INVITATION",
    "ENDED",
)


def upgrade() -> None:
    op.add_column("rare_disease_medicines", sa.Column("official_site", sa.String(500)))
    op.create_table(
        "medicine_clinical_trials",
        sa.Column("trial_id", sa.Integer(), nullable=False),
        sa.Column("medicine_id", sa.Integer(), nullable=False),
        sa.Column("trial_number", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column(
            "trial_status",
            sa.Enum(*STATUSES, name="trial_status", create_constraint=True),
            nullable=False,
        ),
        sa.Column("phase", sa.String(length=50)),
        sa.Column("conditions", sa.String(length=500)),
        sa.Column("sponsor", sa.String(length=255)),
        sa.Column("countries", sa.String(length=1000)),
        sa.Column("registry_updated", sa.Date()),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("source_url", sa.String(length=500)),
        sa.Column("last_verified", sa.Date()),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.func.current_timestamp()),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicines.medicine_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.source_id"]),
        sa.PrimaryKeyConstraint("trial_id"),
        sa.UniqueConstraint("medicine_id", "trial_number"),
        mysql_engine="InnoDB",
    )


def downgrade() -> None:
    op.drop_table("medicine_clinical_trials")
    op.drop_column("rare_disease_medicines", "official_site")
