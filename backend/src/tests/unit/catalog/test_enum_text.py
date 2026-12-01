import pytest

from src.app.catalog.entities import (
    IdentifierKind,
    ProductCategory,
    ProductCondition,
    VerdictStatus,
)

ENUMS = [ProductCondition, ProductCategory, IdentifierKind, VerdictStatus]


@pytest.mark.parametrize("member", [m for enum in ENUMS for m in enum], ids=str)
def test_an_enum_reads_as_its_value_in_text(member):
    """In a log line, a message or a URL, an enum shows its value ("new"),
    not its Python name ("ProductCondition.NEW")."""
    assert str(member) == member.value
    assert f"{member}" == member.value


def test_an_enum_still_equals_its_value():
    assert ProductCondition.USED == "used"
    assert ProductCondition("used") is ProductCondition.USED
