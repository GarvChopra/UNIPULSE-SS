"""Who is signed in, and who is allowed where.

THIS FILE IS ARCHITECTURE FACT 3. The hardest rule in the project is an
authorisation rule that fails silently:

    Industry attaches to a project, never to a student.

A partner may never see a team member by name and may never see a Learning
Ledger. When this breaks NOTHING ERRORS — the wrong person simply sees the
thing, and no test that only checks "the page loads" will notice.

THE DESIGN DECISION THAT MAKES THAT STRUCTURAL: `only()` takes an ALLOW-LIST,
never a deny-list.

    only("student", "faculty", "university_admin")   correct
    deny("industry_partner")                          NOT PROVIDED, on purpose

With a deny-list, protection depends on remembering to name the industry role
on every surface, and a new role added later is granted access to everything by
default. With an allow-list, a role that was not named cannot get in, and
forgetting to update a list denies rather than permits. Failure lands on the
safe side.

Applied to a whole blueprint via `bp.before_request(only(...))`, it covers every
route in that blueprint — including ones written months later by someone who
never read this file. That is the point.
"""

from __future__ import annotations

import hmac
import secrets
from functools import wraps

from flask import current_app, redirect, request, url_for

from ..extensions import db
from ..models.accounts import ROLES, User
from . import tokens

COOKIE_NAME = "unipulse_session"

CSRF_COOKIE = "unipulse_csrf"
CSRF_FIELD = "csrf_token"
_CSRF_CACHE = "_unipulse_csrf"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})


# ── Who is signed in ─────────────────────────────────────────────────────────

_CACHE = "_unipulse_user"


def current_user() -> User | None:
    """The signed-in user, or None. Loaded once per request.

    THE ROLE IS READ FROM THE DATABASE, NEVER FROM THE TOKEN. A token carries
    only the user id. If a role ever changes, the change takes effect on the
    next request rather than whenever that person happens to sign in again —
    and a token cannot assert a role it was not given.

    CACHED ON THE REQUEST, NOT ON `g`, AND THAT MATTERS. `g` belongs to the
    APPLICATION context, not the request. When an app context is already
    pushed — a seeder, a CLI command, flask shell — Flask reuses it instead of
    creating a new one, so a value cached on `g` LEAKS ACROSS EVERY REQUEST in
    that context. A person who signed in mid-script keeps reading as signed
    out; worse, in the other direction one user's identity would be served to
    the next request. Normal serving pushes a fresh app context per request,
    which is exactly why this hides. The request object is per-request by
    definition, so it cannot leak.
    """
    cached = getattr(request, _CACHE, Ellipsis)
    if cached is Ellipsis:
        token = request.cookies.get(COOKIE_NAME, "")
        user_id = tokens.read(token, current_app.config["SECRET_KEY"])
        cached = db.session.get(User, user_id) if user_id else None
        setattr(request, _CACHE, cached)
    return cached


def sign_in(response, user: User):
    """Attach the session cookie to a response.

    httponly     JavaScript cannot read it, so an injected script cannot steal it.
    samesite Lax it is not sent on cross-site POSTs, which blunts CSRF.
    secure       Matches the scheme this request actually arrived on.

    THE BUG THIS REPLACES, because it is worth not repeating: `secure` was tied
    to app.debug. Running `flask run` without --debug then set a Secure cookie
    over plain http, the browser discarded it, and sign-in FAILED SILENTLY —
    correct credentials, a 302, and you are still signed out with nothing in the
    log. Debug mode and "is this connection encrypted" are different questions.

    request.is_secure is accurate on Render because create_app() installs
    ProxyFix, which reads X-Forwarded-Proto from Render's TLS terminator. Without
    that, Flask would see plain http behind the proxy and drop Secure in
    production — the same bug pointing the other way.
    """
    token = tokens.issue(user.id, current_app.config["SECRET_KEY"])
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        samesite="Lax",
        secure=request.is_secure,
        max_age=tokens.SESSION_HOURS * 3600,
    )
    return response


def sign_out(response):
    response.delete_cookie(COOKIE_NAME)
    return response


# ── Who is allowed where ─────────────────────────────────────────────────────

def _validate(roles: tuple[str, ...]) -> tuple[str, ...]:
    """Reject a misspelled role AT IMPORT TIME rather than at request time.

    `only("univeristy_admin")` would otherwise lock out the very people it was
    meant to admit, and the app would start perfectly well.
    """
    unknown = [r for r in roles if r not in ROLES]
    if unknown:
        raise ValueError(f"Unknown role(s) {unknown}. Known roles: {list(ROLES)}")
    if not roles:
        raise ValueError("only() needs at least one role. An empty allow-list admits nobody.")
    return roles


def _refuse():
    """Not signed in -> sign-in page. Signed in but not permitted -> 403.

    The two are kept apart deliberately: redirecting a signed-in person to the
    sign-in page reads as a broken app, and tells them nothing.
    """
    if current_user() is None:
        # full_path, not path: a signed-out admin opening
        # /challenges?domain=water_resources must come back to the filtered
        # list, not to an unfiltered one. Flask appends a bare "?" — drop it.
        wanted = request.full_path.rstrip("?")
        return redirect(url_for("shared.sign_in_page", next=wanted))
    # Signed in, wrong role. Still a (body, 403) tuple — the guards contract and
    # test_auth.py both depend on that. Self-contained HTML (no template lookup,
    # so it works in the throwaway test app too), styled via the site stylesheet.
    return _FORBIDDEN_PAGE, 403


_FORBIDDEN_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>403 · UniPulse</title>
<link rel="stylesheet" href="/static/css/app.css"></head>
<body><main class="page"><div class="empty" style="max-width:520px;margin:60px auto">
<div class="empty__t" style="font-size:18px">You do not have access to this page</div>
<p>This page belongs to a different role. Use the links in the top bar to get to your own screens.</p>
<p style="margin-top:16px"><a class="btn" href="/">Back to the start</a></p>
</div></main></body></html>"""


def only(*roles: str):
    """An allow-list guard. Use as a blueprint-wide before_request hook.

        bp.before_request(only("student", "faculty", "university_admin"))

    Returns None when the request may proceed, which is what before_request
    expects.
    """
    allowed = _validate(roles)

    def guard():
        user = current_user()
        if user is None or user.role not in allowed:
            return _refuse()
        return None

    return guard


def signed_in():
    """Blueprint-wide "any signed-in role may pass". The sibling of only().

        bp.before_request(guards.signed_in())

    Deliberately NOT only(*ROLES), which looks equivalent and is not: an
    allow-list of every role means a role added later is DENIED by default,
    which is right for the industry invariant and wrong here. Screen 3 must stay
    open to everyone — a faculty member noticing a broken handpump is still a
    person on a street.
    """

    def guard():
        return _refuse() if current_user() is None else None

    return guard


def login_required(view):
    """For ONE route any signed-in role may reach, where the blueprint's is not."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return _refuse()
        return view(*args, **kwargs)

    return wrapper


def roles_required(*roles: str):
    """Allow-list guard for ONE route, where the blueprint's own is too broad.

    Example: screen 14 (project) lives in shared/ and is read by university,
    industry and government — but the button that selects a pilot is a
    government officer's alone.
    """
    guard = only(*roles)  # one source of truth for "who may pass"

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            return guard() or view(*args, **kwargs)

        return wrapper

    return decorator


# ── Where it is safe to send someone after signing in ────────────────────────

def safe_next(target: str | None, fallback: str) -> str:
    r"""Only ever redirect inside this site.

    An open redirect turns our sign-in page into a convincing launchpad for
    someone else's: the victim types real credentials on the real domain and
    lands on the attacker's page.

    `startswith("/") and not startswith("//")` is NOT enough, which is the
    trap this function exists for. Browsers follow the WHATWG URL spec and
    treat a backslash as a path separator for http(s), so:

        /\evil.com     -> //evil.com  -> https://evil.com
        /<tab>/evil.com -> //evil.com  (tab, CR and LF are stripped first)

    So strip the characters browsers drop, then reject BOTH separators in the
    second position.
    """
    if not target:
        return fallback
    target = target.strip().translate({0x09: None, 0x0A: None, 0x0D: None})
    if not target.startswith("/") or target[1:2] in ("/", "\\"):
        return fallback
    return target


# ── CSRF ─────────────────────────────────────────────────────────────────────
#
# WHY THIS EXISTS EVEN THOUGH THE SESSION COOKIE IS SameSite=Lax. Lax covers
# authenticated state-changing POSTs — the browser withholds the cookie on a
# cross-site POST, so /sign-out is already a no-op for an attacker. What it
# CANNOT cover is the two endpoints that need no cookie to succeed: /sign-in
# and /register. An attacker's page can auto-POST their own credentials to
# /sign-in, the Set-Cookie is honoured, and the victim is now browsing as the
# attacker — filing reports and writing reflections into someone else's
# account. Raw citizen input is write-once, so that is not cleanly undone.
#
# Double-submit, with stdlib only. No itsdangerous, no Flask-WTF, nothing new
# to pin: the token is rendered into the form by Jinja, so the cookie can stay
# httponly and no JavaScript ever needs to read it.

def csrf_token() -> str:
    """The token for this request. Exposed to every template."""
    token = getattr(request, _CSRF_CACHE, None)
    if token is None:
        token = request.cookies.get(CSRF_COOKIE) or secrets.token_urlsafe(32)
        setattr(request, _CSRF_CACHE, token)
    return token


def csrf_protect():
    """Registered app-wide, so no route can forget it.

    Same reasoning as only(): a check that must be remembered on each of
    fifteen screens is a check that will be missed on one of them.
    """
    if request.method in SAFE_METHODS:
        return None
    sent = request.form.get(CSRF_FIELD, "")
    stored = request.cookies.get(CSRF_COOKIE, "")
    if not stored or not sent or not hmac.compare_digest(sent, stored):
        return (
            "This form has expired. Go back, reload the page and try again.",
            400,
        )
    return None


def attach_csrf_cookie(response):
    """Set the token cookie whenever a page asked for one."""
    token = getattr(request, _CSRF_CACHE, None)
    if token and request.cookies.get(CSRF_COOKIE) != token:
        response.set_cookie(
            CSRF_COOKIE,
            token,
            httponly=True,
            samesite="Lax",
            secure=request.is_secure,
        )
    return response
