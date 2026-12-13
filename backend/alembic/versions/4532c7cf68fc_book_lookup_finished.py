"""When the collectors finished a book's price lookup

``canonical_products.looked_up_at``: set by the collectors when they finished
asking the stores for a book a user added (6h-3), so the book page can stop
saying "still searching". Empty for every book until then; nothing to fill.

Revision ID: 4532c7cf68fc
Revises: d2b6f8a4c071
Create Date: 2026-12-13 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "4532c7cf68fc"
down_revision: str | None = "d2b6f8a4c071"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "canonical_products", sa.Column("looked_up_at", sa.DateTime(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("canonical_products", "looked_up_at")
