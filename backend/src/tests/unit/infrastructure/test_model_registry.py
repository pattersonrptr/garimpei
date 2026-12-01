"""``import src.app`` is the one registry of ORM models (src/app/__init__.py).

Scripts (init_dev_db, create_superuser) and Alembic load models only through
it, so it must load every module's models. Each check runs in a fresh Python:
this test process has already loaded everything through the API.
"""

import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[4]
MODEL_MODULES = sorted(
    "src.app." + ".".join(p.relative_to(BACKEND / "src" / "app").with_suffix("").parts)
    for p in (BACKEND / "src" / "app").glob("*/persistence/models.py")
)


def fresh_python(code: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_importing_the_app_loads_every_module_models():
    result = fresh_python(
        "import sys, src.app\n"
        f"missing = [m for m in {MODEL_MODULES!r} if m not in sys.modules]\n"
        "print(missing)"
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


def test_a_script_can_query_users_with_only_the_registry_loaded():
    """init_dev_db failed at start-up: User's relationship to Subscription
    could not be resolved because billing's models were never loaded."""
    result = fresh_python(
        "import src.app\n"
        "from sqlalchemy.orm import configure_mappers\n"
        "from src.app.infrastructure.database_config import Base\n"
        "configure_mappers()\n"
        "print(sorted(Base.metadata.tables))"
    )
    assert result.returncode == 0, result.stderr
    assert "plans" in result.stdout
    assert "subscriptions" in result.stdout
