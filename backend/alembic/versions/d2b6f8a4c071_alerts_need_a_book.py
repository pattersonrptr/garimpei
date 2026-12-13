"""Every price alert is on a book

Since 6g-2 the API creates alerts only on a book, and 6g-6 deleted the
keyword alerts (no book), so ``price_alerts.canonical_product_id`` is never
empty. Making it NOT NULL lets the code drop its "alert without a book"
branches.

Upgrade fails (and changes nothing) if an alert without a book is left; run
6g-6's migration first.

Revision ID: d2b6f8a4c071
Revises: c4a9e2f7b153
Create Date: 2026-12-13 18:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d2b6f8a4c071"
down_revision: str | None = "c4a9e2f7b153"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "price_alerts",
        "canonical_product_id",
        existing_type=sa.Integer(),
        nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "price_alerts",
        "canonical_product_id",
        existing_type=sa.Integer(),
        nullable=True,
    )
