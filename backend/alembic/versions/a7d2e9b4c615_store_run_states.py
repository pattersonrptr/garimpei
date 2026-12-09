"""Store run states: each store's collection state

What the daily collection remembers about a store between runs, kept by the
backend instead of the scrapers' Redis (Phase 6, slice 6f-2a, decisions 16
and 19). One row per store, deleted with the store.

Revision ID: a7d2e9b4c615
Revises: f3a8c1d7e246
Create Date: 2026-12-09 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a7d2e9b4c615"
down_revision: str | None = "f3a8c1d7e246"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "store_run_states",
        sa.Column(
            "store_id",
            sa.Integer(),
            sa.ForeignKey("source_websites.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("last_run", sa.Date(), nullable=True),
        sa.Column("last_blocked", sa.Date(), nullable=True),
        sa.Column("paused_until", sa.Date(), nullable=True),
        sa.Column("failed_on", sa.Date(), nullable=True),
        sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_offer_count", sa.Integer(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.CheckConstraint("failed_attempts >= 0", name="ck_store_run_states_attempts"),
        sa.CheckConstraint(
            "last_offer_count IS NULL OR last_offer_count >= 0",
            name="ck_store_run_states_offer_count",
        ),
    )


def downgrade() -> None:
    op.drop_table("store_run_states")
