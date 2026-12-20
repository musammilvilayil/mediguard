"""Argon2id password hashing."""

import threading

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Each hash needs 64 MB, so a burst of sign-ins must not run all at once.
_few_at_once = threading.Semaphore(4)
_hasher = PasswordHasher()  # argon2-cffi's defaults: Argon2id, RFC 9106 low-memory profile

# Checked when an email is unknown, so a login attempt takes the same time either way.
_DUMMY_HASH = _hasher.hash("no account uses this password")


def hash_password(password: str) -> str:
    with _few_at_once:
        return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        with _few_at_once:
            matches = _hasher.verify(password_hash or _DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return matches and password_hash is not None


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)
