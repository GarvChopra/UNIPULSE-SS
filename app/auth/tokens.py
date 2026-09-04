"""Signed session tokens. JWT, HS256.

JWT rather than a server-side session because the app is then stateless: adding
a second Render instance changes nothing (architecture §10). It is carried in an
httponly cookie, not an Authorization header, because there is no API — Jinja
renders server-side and the browser is the only client.

The secret arrives as an ARGUMENT, so this file needs no Flask and no app to be
tested. guards.py supplies it from current_app.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

ALGORITHM = "HS256"
SESSION_HOURS = 12


def issue(user_id: int, secret: str, hours: int = SESSION_HOURS) -> str:
    """Sign a token for this user."""
    if not secret:
        raise ValueError("Refusing to sign a token with an empty secret.")
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=hours)},
        secret,
        algorithm=ALGORITHM,
    )


def read(token: str, secret: str) -> int | None:
    """Return the user id, or None if the token is missing, bad or expired.

    ONE return value for every failure, on purpose. A caller must not be able
    to tell an expired token from a forged one — and there is nothing useful it
    could do differently anyway: both mean "sign in again".

    `algorithms` is pinned to HS256. Accepting whatever the token's own header
    claims is the classic JWT vulnerability: a forged token asking to be
    verified with "none" would otherwise be trusted.
    """
    if not token or not secret:
        return None
    try:
        claims = jwt.decode(token, secret, algorithms=[ALGORITHM])
        return int(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        return None
