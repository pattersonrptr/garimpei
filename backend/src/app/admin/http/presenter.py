"""Admin responses as the admin page and the scrapers read them
(JSON:API-like, kebab-case)."""

from src.app.admin.entities import AdminSummary


def present_summary(summary: AdminSummary) -> dict:
    return {
        "data": {
            "type": "admin-summary",
            "id": "1",
            "attributes": {
                "total-users": summary.users.total,
                "active-users": summary.users.active,
                "total-products": summary.products,
                "total-alerts": summary.alerts.total,
                "active-alerts": summary.alerts.active,
                "total-source-websites": summary.stores.total,
                "active-source-websites": summary.stores.active,
            },
        }
    }
