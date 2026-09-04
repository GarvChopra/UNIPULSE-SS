"""Auth checks. Plain asserts, no framework, no database, no .env.

Run:  .venv\\Scripts\\python tests\\test_auth.py

THE POINT OF THIS FILE is the last group: the industry invariant is an
authorisation rule and it fails SILENTLY. Nothing errors when it breaks — a
partner simply sees a student's name, or a Learning Ledger, and every page still
returns 200. A test that only checks "the page loads" would pass forever.
"""

from __future__ import annotations

import pathlib
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import jwt  # noqa: E402
from flask import Blueprint, Flask, request  # noqa: E402

from app.auth import guards, tokens  # noqa: E402
from app.auth.passwords import (  # noqa: E402
    MAX_PASSWORD_BYTES,
    PasswordError,
    hash_password,
    verify_password,
)

SECRET = "test-secret-not-a-real-one"


class FakeUser:
    """Enough of a User for a guard. Keeps these tests off the database."""

    def __init__(self, role: str):
        self.role = role
        self.id = 1
        self.display_name = "Test"


# ── Passwords ────────────────────────────────────────────────────────────────

def test_password_round_trip() -> None:
    h = hash_password("a-good-enough-password")
    assert h != "a-good-enough-password", "the password was stored in the clear"
    assert verify_password("a-good-enough-password", h)
    assert not verify_password("a-good-enough-passworD", h)


def test_over_long_password_is_refused_not_truncated() -> None:
    """bcrypt silently ignores everything past 72 bytes. We refuse instead.

    Truncating would mean two different long passwords both authenticate, and
    nobody was told their password got shorter.
    """
    try:
        hash_password("x" * (MAX_PASSWORD_BYTES + 1))
    except PasswordError:
        pass
    else:
        raise AssertionError("an over-long password was accepted and silently truncated")

    # A Hindi passphrase hits the byte limit at ~24 characters, so this is not
    # a theoretical case for this project.
    long_hindi = "पासवर्ड" * 6
    assert len(long_hindi.encode("utf-8")) > MAX_PASSWORD_BYTES
    try:
        hash_password(long_hindi)
    except PasswordError:
        pass
    else:
        raise AssertionError("an over-long Devanagari password was silently truncated")


def test_verify_never_raises_on_junk() -> None:
    """A login attempt is untrusted input; bad input must fail like a wrong password."""
    for plain, hashed in [("", ""), ("x", "not-a-hash"), ("x" * 500, "not-a-hash")]:
        assert verify_password(plain, hashed) is False


# ── Tokens ───────────────────────────────────────────────────────────────────

def test_token_round_trip() -> None:
    assert tokens.read(tokens.issue(42, SECRET), SECRET) == 42


def test_token_signed_with_another_secret_is_rejected() -> None:
    assert tokens.read(tokens.issue(42, "someone-elses-secret"), SECRET) is None


def test_expired_token_is_rejected() -> None:
    assert tokens.read(tokens.issue(42, SECRET, hours=-1), SECRET) is None


def test_alg_none_forgery_is_rejected() -> None:
    """The classic JWT hole: trusting the algorithm the token itself asks for.

    A token that says alg=none carries no signature at all, so accepting it
    means anyone can mint a session for any user id.
    """
    forged = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        key="",
        algorithm="none",
    )
    assert tokens.read(forged, SECRET) is None


def test_refuses_to_sign_with_an_empty_secret() -> None:
    try:
        tokens.issue(1, "")
    except ValueError:
        pass
    else:
        raise AssertionError("signed a token with no secret — every token would be forgeable")


# ── Guards. THE INDUSTRY INVARIANT. ──────────────────────────────────────────

def _app_guarded_by(*roles: str) -> Flask:
    """A throwaway app whose one page is protected by only(*roles)."""
    app = Flask(__name__)
    app.config["SECRET_KEY"] = SECRET
    bp = Blueprint("guarded", __name__)
    bp.before_request(guards.only(*roles))

    @bp.get("/ledger")
    def ledger():
        return "a student's Learning Ledger", 200

    app.register_blueprint(bp)

    # _refuse() redirects to shared.sign_in_page, so that endpoint must exist
    # under that exact name for the not-signed-in path to be exercised.
    shared = Blueprint("shared", __name__)

    @shared.get("/sign-in")
    def sign_in_page():
        return "sign in", 200

    app.register_blueprint(shared)
    return app


def _get_as(app: Flask, role: str | None):
    with app.test_request_context("/ledger"):
        # Pre-seeding the request-level cache short-circuits current_user()'s
        # database load, so these tests exercise the real guard without needing
        # Neon awake.
        setattr(request, guards._CACHE, FakeUser(role) if role else None)
        response = app.preprocess_request()
        if response is not None:
            return response
    return None


def test_industry_partner_cannot_reach_a_university_surface() -> None:
    """THE ONE THAT MATTERS. Industry attaches to a project, never to a student.

    The Learning Ledger is student- and college-visible and NEVER
    industry-visible. If this ever passes for industry_partner, a partner is
    reading a named student's learning record.
    """
    app = _app_guarded_by("student", "faculty", "university_admin")

    blocked = _get_as(app, "industry_partner")
    assert blocked is not None, (
        "AN INDUSTRY PARTNER REACHED A UNIVERSITY-ONLY SURFACE. "
        "The industry invariant is broken and nothing else will tell you."
    )
    assert isinstance(blocked, tuple) and blocked[1] == 403, (
        f"expected a 403 for a signed-in but unauthorised role, got {blocked!r}"
    )

    # And the people who should get in, do.
    for role in ("student", "faculty", "university_admin"):
        assert _get_as(app, role) is None, f"{role} was wrongly refused"


def test_a_signed_out_visitor_is_sent_to_sign_in_not_given_a_403() -> None:
    """Redirecting a signed-in person to sign-in reads as a broken app; keep them apart."""
    app = _app_guarded_by("student")
    response = _get_as(app, None)
    assert response is not None
    assert getattr(response, "status_code", None) == 302, "not-signed-in should redirect"


def test_only_is_an_allow_list_so_a_new_role_is_denied_by_default() -> None:
    """The whole reason only() takes an allow-list rather than a deny-list.

    A deny-list would grant every future role access to everything until
    somebody remembered to add it. Here, a role nobody named cannot get in.
    """
    app = _app_guarded_by("student")
    for outsider in ("citizen", "faculty", "university_admin", "industry_partner",
                     "government_officer"):
        assert _get_as(app, outsider) is not None, f"{outsider} got in through an allow-list"


def test_a_misspelled_role_fails_immediately() -> None:
    """only("univeristy_admin") would lock out the people it meant to admit.

    The app would start perfectly well and the mistake would surface as "why
    can't the IIC open this page" days later.
    """
    for bad in (("univeristy_admin",), ("student", "typo"), ()):
        try:
            guards.only(*bad)
        except ValueError:
            continue
        raise AssertionError(f"only{bad} was accepted; a misspelled role must fail loudly")


def test_identity_is_not_cached_across_requests() -> None:
    """REGRESSION. current_user() cached on `g`, and `g` is NOT per-request.

    `g` belongs to the application context. When one is already pushed — a
    seeder, a CLI command, flask shell — Flask REUSES it rather than creating a
    new one, so the cached value leaked into every later request in that
    context. The symptom was a correct sign-in that left you signed out; the
    same leak in the other direction would serve one person's identity to the
    next request.

    Normal serving pushes a fresh app context per request, which is precisely
    why this hid. Step 7's seeder runs inside an app context.
    """
    app = _app_guarded_by("student")

    with app.app_context():  # the outer context that caused the leak
        with app.test_request_context("/ledger"):
            setattr(request, guards._CACHE, None)
            first = app.preprocess_request()
        assert first is not None, "a signed-out request should have been refused"

        # A SECOND, separate request in the SAME app context must not inherit
        # the first request's cached identity.
        with app.test_request_context("/ledger"):
            setattr(request, guards._CACHE, FakeUser("student"))
            second = app.preprocess_request()
        assert second is None, (
            "the previous request's identity leaked into this one — "
            "current_user() is caching somewhere that outlives a request"
        )


def main() -> int:
    checks = [
        test_password_round_trip,
        test_over_long_password_is_refused_not_truncated,
        test_verify_never_raises_on_junk,
        test_token_round_trip,
        test_token_signed_with_another_secret_is_rejected,
        test_expired_token_is_rejected,
        test_alg_none_forgery_is_rejected,
        test_refuses_to_sign_with_an_empty_secret,
        test_industry_partner_cannot_reach_a_university_surface,
        test_a_signed_out_visitor_is_sent_to_sign_in_not_given_a_403,
        test_only_is_an_allow_list_so_a_new_role_is_denied_by_default,
        test_a_misspelled_role_fails_immediately,
        test_identity_is_not_cached_across_requests,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
