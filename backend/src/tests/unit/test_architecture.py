"""Architecture rules checked on every run (docs/architecture/README.md).

A module's top-level files (entities, use cases, ports and its own rules) are
its core. Only ``wiring.py`` and the ``http/``, ``persistence/`` and
``adapters/`` folders may reach another module.
"""

import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[2] / "app"
SHARED = {"web", "infrastructure"}
MODULES = sorted(
    p.name
    for p in APP.iterdir()
    if p.is_dir() and (p / "__init__.py").exists() and p.name not in SHARED
)
FRAMEWORKS = ("fastapi", "sqlalchemy", "pydantic", "celery", "requests", "jose")


def imported_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def core_files(module: str) -> list[Path]:
    return [
        p
        for p in sorted((APP / module).glob("*.py"))
        if p.name not in ("__init__.py", "wiring.py")
    ]


def test_every_module_is_checked():
    assert {"accounts", "alerts", "billing", "catalog", "searches", "stores"} <= set(
        MODULES
    )


@pytest.mark.parametrize("module", MODULES)
def test_a_module_core_imports_no_other_module(module):
    others = {f"src.app.{m}" for m in MODULES + sorted(SHARED) if m != module}
    leaks = [
        f"{path.name} imports {name}"
        for path in core_files(module)
        for name in sorted(imported_names(path))
        if any(name == o or name.startswith(o + ".") for o in others)
    ]
    assert leaks == [], "use a port in ports.py and an adapter instead"


@pytest.mark.parametrize("module", MODULES)
def test_entities_and_use_cases_import_no_framework(module):
    leaks = [
        f"{path.name} imports {name}"
        for path in core_files(module)
        if path.name in ("entities.py", "use_cases.py")
        for name in sorted(imported_names(path))
        if name.split(".")[0] in FRAMEWORKS
    ]
    assert leaks == []
