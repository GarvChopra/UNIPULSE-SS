"""services/drafting.py — the challenge-statement draft, and its fallback.

Run:  .venv\\Scripts\\python tests\\test_drafting.py

No network, no database, no app, no .env. The Groq call itself is not exercised
here (that needs a key and a network); what is pinned is that every failure path
raises DraftingError so the caller falls back, and that the fallback produces a
usable statement from the reports alone.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.services import drafting  # noqa: E402

REPORTS = [
    "The wall of the school keeps cracking after every repair.",
    "स्कूल की दीवार में दरार फिर आ गई है।",
    "Same crack came back within a month of the plaster.",
]


def test_no_reports_raises_rather_than_drafting_from_nothing():
    try:
        drafting.draft_challenge_statement(
            [], "Education", "Knowledge Park", api_key="k", model="m"
        )
    except drafting.DraftingError:
        return
    raise AssertionError("empty report list should raise DraftingError")


def test_no_api_key_raises_so_the_caller_falls_back():
    try:
        drafting.draft_challenge_statement(
            REPORTS, "Education", "Knowledge Park", api_key="", model="m"
        )
    except drafting.DraftingError:
        return
    raise AssertionError("a missing api key should raise DraftingError")


def test_every_groq_failure_is_wrapped_so_the_caller_can_catch_it():
    # The route does `except drafting.DraftingError`. groq raises several
    # unrelated classes (auth, rate limit, timeout, connection), so the module
    # must translate all of them — a stand-in client that raises an arbitrary
    # error stands in for any of those here, with no network.
    class Boom(RuntimeError):
        pass

    real = drafting.groq.Groq
    drafting.groq.Groq = lambda **_: (_ for _ in ()).throw(Boom("upstream is down"))
    try:
        drafting.draft_challenge_statement(
            REPORTS, "Education", "Knowledge Park", api_key="k", model="m"
        )
    except drafting.DraftingError:
        return
    except Exception as exc:  # noqa: BLE001
        raise AssertionError(f"leaked a {type(exc).__name__} the caller will not catch")
    finally:
        drafting.groq.Groq = real
    raise AssertionError("a client failure should have raised DraftingError")


def test_the_fallback_uses_the_reports_and_reads_as_a_draft():
    text = drafting.assembled_statement(REPORTS, "Education", "Knowledge Park")
    assert "Knowledge Park" in text
    assert "3 reports" in text
    assert REPORTS[0] in text
    # It must not pretend to diagnose — no "because", no "caused by".
    assert "caused by" not in text.lower()


def test_the_fallback_survives_an_empty_report_list():
    text = drafting.assembled_statement([], "Education", "Knowledge Park")
    assert "Knowledge Park" in text
    assert "0 reports" in text


def main() -> int:
    checks = [
        test_no_reports_raises_rather_than_drafting_from_nothing,
        test_no_api_key_raises_so_the_caller_falls_back,
        test_every_groq_failure_is_wrapped_so_the_caller_can_catch_it,
        test_the_fallback_uses_the_reports_and_reads_as_a_draft,
        test_the_fallback_survives_an_empty_report_list,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
