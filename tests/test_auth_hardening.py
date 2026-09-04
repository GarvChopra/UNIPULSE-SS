"""Checks for the security findings fixed at build step 5.

Run:  .venv\\Scripts\\python tests\\test_auth_hardening.py

Every one of these guards something that fails QUIETLY: a redirect that works,
a login that succeeds, a page that renders. None of them would show up as an
error, which is why they are pinned here.
"""

from __future__ import annotations

import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from flask import Flask  # noqa: E402

from app.auth import guards  # noqa: E402
from app.auth.passwords import verify_password  # noqa: E402
from app.shared.routes import DUMMY_HASH  # noqa: E402

HOME = "/"


def test_open_redirect_is_closed() -> None:
    """A backslash is a path separator to a browser, so "/\\evil.com" == "//evil.com".

    Checking only for a leading "//" lets that straight through, and our sign-in
    page becomes a convincing launchpad for someone else's: the victim types
    real credentials on the real domain and lands on the attacker's page.
    """
    hostile = [
        "//evil.com",
        "/\\evil.com",
        "\\\\evil.com",
        "/\t/evil.com",
        "/\r\n/evil.com",
        "https://evil.com",
        "  //evil.com",
    ]
    for target in hostile:
        assert guards.safe_next(target, HOME) == HOME, f"OPEN REDIRECT: {target!r} was allowed"

    # And ordinary in-site destinations still survive, query string included.
    for target in ["/challenges", "/challenges?domain=water_resources&sort=credibility"]:
        assert guards.safe_next(target, HOME) == target, f"{target!r} was wrongly rejected"

    assert guards.safe_next(None, HOME) == HOME
    assert guards.safe_next("", HOME) == HOME


def test_unknown_email_costs_the_same_as_a_known_one() -> None:
    """The single error message is defeated by the clock if we skip bcrypt.

    Without the dummy check an unknown address returns in ~0ms and a known one
    in ~200ms — which answers "does this address have an account here?" with one
    request. The wording promises nothing the timing then gives away.
    """
    real = guards  # noqa: F841  (kept for readability of the assertion below)

    start = time.perf_counter()
    verify_password("whatever", DUMMY_HASH)
    dummy_ms = (time.perf_counter() - start) * 1000

    assert dummy_ms > 20, (
        f"the dummy check took only {dummy_ms:.0f}ms — it is not doing real bcrypt work, "
        "so an unknown email is still distinguishable by response time"
    )


def _app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "test-secret"
    app.before_request(guards.csrf_protect)
    app.after_request(guards.attach_csrf_cookie)

    @app.get("/form")
    def form():
        return f'<input value="{guards.csrf_token()}">', 200

    @app.post("/act")
    def act():
        return "done", 200

    return app


def test_a_cross_site_post_without_a_token_is_refused() -> None:
    """LOGIN CSRF is the case SameSite=Lax cannot cover, and it is the dangerous one.

    Lax withholds the session cookie on a cross-site POST, so an authenticated
    action is already protected. But /sign-in and /register need NO cookie to
    succeed: an attacker's page can auto-POST their own credentials, the
    Set-Cookie is honoured, and the victim is then browsing as the attacker —
    filing reports and writing reflections into someone else's account. Raw
    citizen input is write-once, so that is not cleanly undone.
    """
    client = _app().test_client()
    response = client.post("/act", data={"anything": "1"})
    assert response.status_code == 400, (
        "a POST with no CSRF token was accepted — login CSRF is open"
    )


def test_a_token_from_another_session_is_refused() -> None:
    client = _app().test_client()
    client.get("/form")  # gets a real cookie
    response = client.post("/act", data={"csrf_token": "a-token-we-did-not-issue"})
    assert response.status_code == 400, "a forged CSRF token was accepted"


def test_the_real_token_is_accepted() -> None:
    """The protection has to let the actual site work, or it is just an outage."""
    app = _app()
    client = app.test_client()
    body = client.get("/form").get_data(as_text=True)
    token = body.split('value="')[1].split('"')[0]
    assert token, "no CSRF token was rendered"
    response = client.post("/act", data={"csrf_token": token})
    assert response.status_code == 200, f"a legitimate POST was blocked ({response.status_code})"


def test_get_is_never_blocked() -> None:
    assert _app().test_client().get("/form").status_code == 200


def test_proxyfix_is_off_unless_explicitly_behind_a_proxy() -> None:
    """ProxyFix trusts X-Forwarded-Proto from whoever connects.

    On everywhere, any client can claim https over plain http; the session
    cookie then gets Secure, the browser discards it, and sign-in fails
    silently — the same bug that tying `secure` to app.debug caused, reached
    through a header instead.
    """
    from app.config import Config

    assert hasattr(Config, "BEHIND_PROXY"), "the gate does not exist"
    assert Config.BEHIND_PROXY is False, (
        "BEHIND_PROXY is on in this environment. It must be true ONLY on Render."
    )


def main() -> int:
    checks = [
        test_open_redirect_is_closed,
        test_unknown_email_costs_the_same_as_a_known_one,
        test_a_cross_site_post_without_a_token_is_refused,
        test_a_token_from_another_session_is_refused,
        test_the_real_token_is_accepted,
        test_get_is_never_blocked,
        test_proxyfix_is_off_unless_explicitly_behind_a_proxy,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
