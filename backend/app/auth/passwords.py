"""Password hashing with argon2id."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_LENGTH = 12
MAX_LENGTH = 256  # bounds the hashing work an attacker can force

_hasher = PasswordHasher()
# Checked against when the account does not exist, so the response takes the same time.
_DUMMY_HASH = _hasher.hash("placeholder-password-never-used")


def check_strength(password: str) -> str | None:
    """Return why a new password is unacceptable, or None if it is fine."""
    if len(password) < MIN_LENGTH:
        return f"Use at least {MIN_LENGTH} characters."
    if len(password) > MAX_LENGTH:
        return f"Use at most {MAX_LENGTH} characters."
    return None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def spend_equal_time() -> None:
    """Do the same work as a real check, for unknown accounts."""
    verify_password(_DUMMY_HASH, "not-the-password")
