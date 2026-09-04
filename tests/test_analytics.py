"""The government dashboard's one piece of judgement: how a count is phrased.

Run:  .venv\\Scripts\\python tests\\test_analytics.py

No network, no database, no app, no .env.

THE FAILURE THIS GUARDS IS A FABRICATED NUMBER. A dashboard that shows "0
patents" reads as a measured result; "none recorded yet" reads as an empty
field. One of those is honest and the other is the thing the integrity rule
forbids — and the difference is one line of code here.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.services import analytics  # noqa: E402


def test_a_plain_tally_shows_zero_as_zero():
    """Zero reports is a real measurement — a government officer needs to see it,
    not an amber apology for a number that is genuinely nought."""
    assert analytics.tally(0) == analytics.Figure("0", False)
    assert analytics.tally(6) == analytics.Figure("6", False)


def test_a_field_nobody_has_filled_reads_as_empty_not_as_zero():
    """Patents and startups: the PS names them as required fields. Zero there
    means "nobody has filed one", which is not the same claim as "we measured
    zero" — and the amber spine says so."""
    empty = analytics.recorded(0)
    assert empty.text == analytics.NONE_YET
    assert empty.awaiting is True
    assert analytics.recorded(2) == analytics.Figure("2", False)


def test_zero_is_treated_differently_by_tally_and_recorded():
    """The whole point of having both: tally(0) is a fact, recorded(0) is a
    gap. If these ever collapse into one, the dashboard starts either
    apologising for real zeros or dressing up empty fields as results."""
    assert analytics.tally(0).awaiting is False
    assert analytics.recorded(0).awaiting is True


def test_completion_never_invents_a_percentage_for_a_plan_that_does_not_exist():
    """0 of 0 milestones is a project with no plan set — not 100%, not 0%.
    Both of those would be a number with nothing behind it."""
    none_set = analytics.completion(0, 0)
    assert none_set.text == "no milestones set yet"
    assert none_set.awaiting is True


def test_completion_of_real_milestones_is_a_plain_progress_line():
    """An in-progress project is progressing, not "awaiting data" — the amber
    spine is for nothing-behind-it, never for work that is simply not finished."""
    mid = analytics.completion(2, 5)
    assert mid.text == "2 of 5 milestones done"
    assert mid.awaiting is False
    assert analytics.completion(5, 5) == analytics.Figure("5 of 5 milestones done", False)


def test_impact_reads_awaiting_until_an_outcome_is_actually_verified():
    """Outcomes are never auto-verified (invariant). A finished project with no
    verified before/after outcome still reads "awaiting data" — impact is not
    assumed from milestones."""
    assert analytics.impact({}).text == analytics.AWAITING
    assert analytics.impact({"awaiting_data": 3}).awaiting is True
    assert analytics.impact({"awaiting_data": 5, "not_achieved": 1}).text == analytics.AWAITING


def test_impact_reports_verified_outcomes_when_there_are_any():
    got = analytics.impact({"verified": 2, "awaiting_data": 4})
    assert got.text == "2 verified"
    assert got.awaiting is False


def main() -> int:
    checks = [
        test_a_plain_tally_shows_zero_as_zero,
        test_a_field_nobody_has_filled_reads_as_empty_not_as_zero,
        test_zero_is_treated_differently_by_tally_and_recorded,
        test_completion_never_invents_a_percentage_for_a_plan_that_does_not_exist,
        test_completion_of_real_milestones_is_a_plain_progress_line,
        test_impact_reads_awaiting_until_an_outcome_is_actually_verified,
        test_impact_reports_verified_outcomes_when_there_are_any,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
