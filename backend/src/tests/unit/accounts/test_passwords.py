"""Password hashing (bcrypt), without passlib."""

from src.app.accounts.adapters.passwords import hash_password, verify_password

# celery_user's hash in src/scripts/fixtures.py, made by passlib.
PASSLIB_HASH = "$2b$12$TTn3Ejs8VBS9hHnUHN3bhesd/tOw1jqo5GVZHjm9f.XENVyhLz.QC"


def test_a_password_matches_its_own_hash():
    assert verify_password("Garimpei@2026", hash_password("Garimpei@2026"))


def test_a_wrong_password_does_not_match():
    assert not verify_password("garimpei@2026", hash_password("Garimpei@2026"))


def test_a_hash_made_by_passlib_still_matches():
    """Users created before the switch keep signing in."""
    assert verify_password("celery_user_password", PASSLIB_HASH)
    assert not verify_password("another_password", PASSLIB_HASH)


def test_new_hashes_are_salted_bcrypt():
    first, second = hash_password("same"), hash_password("same")
    assert first.startswith("$2b$")
    assert first != second


def test_only_the_first_72_bytes_of_a_long_password_count_as_before():
    """bcrypt reads 72 bytes; passlib cut the rest, so people with longer
    passwords keep signing in. Newer bcrypt refuses them instead of cutting."""
    hashed = hash_password("a" * 72 + "tail one")
    assert verify_password("a" * 72 + "tail one", hashed)
    assert verify_password("a" * 72 + "another tail", hashed)
    assert verify_password("ç" * 50, hash_password("ç" * 50))  # 100 bytes


def test_a_damaged_hash_matches_nothing_instead_of_failing():
    assert verify_password("anything", "not-a-hash") is False
    assert verify_password("anything", "") is False
