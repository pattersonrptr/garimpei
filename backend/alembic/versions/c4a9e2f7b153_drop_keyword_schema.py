"""Drop the keyword-search schema (6g-7)

6g-6 deleted the keyword data; nothing reads these any more. Drops the
saved searches (``search_configs``), their runs (``search_execution_logs``),
their stores (``search_config_source_website``) and
``price_alerts.search_config_id``. ``price_alerts.search_term`` stays: it
holds the alert's title (the book's), shown on the site and in e-mails.

Downgrade recreates the tables and the column, empty.

Revision ID: c4a9e2f7b153
Revises: b8f3d1e6a927
Create Date: 2026-12-13 17:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4a9e2f7b153"
down_revision: str | None = "b8f3d1e6a927"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index("ix_price_alert_search_config_id", table_name="price_alerts")
    op.drop_constraint(
        "price_alerts_search_config_id_fkey", "price_alerts", type_="foreignkey"
    )
    op.drop_column("price_alerts", "search_config_id")
    op.drop_table("search_execution_logs")
    op.drop_table("search_config_source_website")
    op.drop_index("ix_search_config_term", table_name="search_configs")
    op.drop_index("ix_search_config_active", table_name="search_configs")
    op.drop_table("search_configs")


def downgrade() -> None:
    op.create_table(
        "search_configs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("search_term", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("frequency_days", sa.Integer(), nullable=False),
        sa.Column("preferred_time", sa.Time(), nullable=False),
        sa.Column("search_metadata", sa.JSON(), nullable=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_search_config_active", "search_configs", ["is_active"])
    op.create_index("ix_search_config_term", "search_configs", ["search_term"])
    op.create_table(
        "search_config_source_website",
        sa.Column(
            "search_config_id",
            sa.Integer(),
            sa.ForeignKey("search_configs.id"),
            primary_key=True,
        ),
        sa.Column(
            "source_website_id",
            sa.Integer(),
            sa.ForeignKey("source_websites.id"),
            primary_key=True,
        ),
    )
    op.create_table(
        "search_execution_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "search_config_id",
            sa.Integer(),
            sa.ForeignKey("search_configs.id"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("results_count", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.String(1000), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("listings_found", sa.Integer(), nullable=True),
        sa.Column("listings_checked", sa.Integer(), nullable=True),
    )
    op.add_column(
        "price_alerts", sa.Column("search_config_id", sa.Integer(), nullable=True)
    )
    op.create_foreign_key(
        "price_alerts_search_config_id_fkey",
        "price_alerts",
        "search_configs",
        ["search_config_id"],
        ["id"],
    )
    op.create_index(
        "ix_price_alert_search_config_id", "price_alerts", ["search_config_id"]
    )
