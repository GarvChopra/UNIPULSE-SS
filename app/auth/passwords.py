"""Password hashing. bcrypt, and nothing clever.

No Flask import: this is pure, so it is testable without an app or a database.
"""

from __future__ import annotations

import bcrypt

# bcrypt hashes at most 72 BYTES and historically ignored everything after that
# SILENTLY — meaning two different long passwords could both authenticate. We
# reject instead of truncating, because a truncated password is a weaker
# password that nobody was told about. Bytes, not characters: one Devanagari
# character is three bytes in UTF-8, so a Hindi passphrase reaches the limit in
# 24 characters.
MAX_PASSWORD_BYTES = 72
MIN_PASSWORD_CHARS = 8


class PasswordError(ValueError):
    """The password cannot be used. The message is safe to show a person."""


def hash_password(plain: str) -> str:
    """Hash a new password, or raise PasswordError explaining why it cannot be."""
    encoded = _check(plain)
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    """True if the password matches. Never raises on bad input — just False.

    A login attempt is untrusted input: an over-long or malformed password must
    fail the same way a wrong one does, not with a different error a caller
    could use to tell the two apart.
    """
    if not plain or not hashed:
        return False
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("ascii"))
    except (ValueError, UnicodeError):
        return False


def _check(plain: str) -> bytes:
    if not isinstance(plain, str) or not plain:
        raise PasswordError("Enter a password.")
    if len(plain) < MIN_PASSWORD_CHARS:
        raise PasswordError(
            f"Use at least {MIN_PASSWORD_CHARS} characters."
        )
    encoded = plain.encode("utf-8")
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise PasswordError(
            "That password is too long. Use a shorter one — "
            f"up to {MAX_PASSWORD_BYTES} bytes."
        )
    return encoded
