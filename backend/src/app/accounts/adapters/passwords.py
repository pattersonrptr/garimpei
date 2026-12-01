"""Password hashing with bcrypt.

bcrypt reads at most 72 bytes of a password. passlib, used before, cut the rest
silently; newer bcrypt refuses longer passwords instead. Cutting here keeps
every existing password working.
"""

import bcrypt

_BCRYPT_MAX_BYTES = 72


def _secret(password: str) -> bytes:
    return password.encode("utf-8")[:_BCRYPT_MAX_BYTES]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_secret(password), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    """False for a wrong password, and for a stored hash that is not bcrypt."""
    try:
        return bcrypt.checkpw(_secret(password), hashed.encode("ascii"))
    except ValueError:
        return False
