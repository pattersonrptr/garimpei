"""Delete the keyword-search data (6g-6)

Phase 6 retired keyword search (decisions 5, 6 and 21 in
docs/plan/phase-6-books-on-demand.md): every alert is on a book, the
collectors look books up by ISBN, and nothing reads keyword data any more.
This deletes it:

- the keyword alerts (no book), soft-deleted ones included, with their
  notification logs and their stores;
- the saved searches, their stores and their runs;
- the listings linked to no book, with their price history (cascade).
  Notification logs of book alerts that point at one keep the log, without
  the listing (``ON DELETE SET NULL``);
- and switches Enjoei off: it only had a keyword scraper.

The tables and columns stay until 6g-7 drops them.

Downgrade switches Enjoei back on; the deleted rows do not come back (restore
a database dump for that).

Revision ID: b8f3d1e6a927
Revises: a7d2e9b4c615
Create Date: 2026-12-13 16:30:00.000000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b8f3d1e6a927"
down_revision: str | None = "a7d2e9b4c615"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KEYWORD_ALERTS = "SELECT id FROM price_alerts WHERE canonical_product_id IS NULL"


def upgrade() -> None:
    op.execute(
        f"DELETE FROM notification_logs WHERE price_alert_id IN ({KEYWORD_ALERTS})"
    )
    op.execute(
        "DELETE FROM price_alert_source_website "
        f"WHERE price_alert_id IN ({KEYWORD_ALERTS})"
    )
    op.execute("DELETE FROM price_alerts WHERE canonical_product_id IS NULL")
    op.execute("UPDATE price_alerts SET search_config_id = NULL")
    op.execute("DELETE FROM search_execution_logs")
    op.execute("DELETE FROM search_config_source_website")
    op.execute("DELETE FROM search_configs")
    op.execute("DELETE FROM products WHERE canonical_product_id IS NULL")
    op.execute("UPDATE source_websites SET is_active = false WHERE name = 'enjoei'")


def downgrade() -> None:
    op.execute("UPDATE source_websites SET is_active = true WHERE name = 'enjoei'")
