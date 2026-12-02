"""Book additions: who added which book, and when

The rows the daily limits on adding books count (Phase 6, slice 6e-1). No
foreign keys on purpose: it is a log for counting.

Revision ID: f3a8c1d7e246
Revises: e5f1a7c3d904
Create Date: 2026-12-02 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f3a8c1d7e246"
down_revision: str | None = "e5f1a7c3d904"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "book_additions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("canonical_product_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_book_additions_created_at", "book_additions", ["created_at"])
    op.create_index(
        "ix_book_additions_user_created_at",
        "book_additions",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_book_additions_user_created_at", table_name="book_additions")
    op.drop_index("ix_book_additions_created_at", table_name="book_additions")
    op.drop_table("book_additions")
