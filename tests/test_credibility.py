"""The credibility score's checks. No network, no database, no app, no .env.

Run:  .venv\\Scripts\\python tests\\test_credibility.py

THIS IS THE MODULE MOST LIKELY TO BE WRONG WITHOUT ANYONE NOTICING. Every
failure it can have produces a plausible number: a missing input counted as
zero, a divisor that includes what was never answered, a weighting that quietly
inverts a rule stated in words. None of them raises.

The first check is the important one — it is the rule CLAUDE.md states in prose,
turned into arithmetic, so prose and code cannot drift apart.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.config import Config  # noqa: E402
from app.services.credibility import (  # noqa: E402
    INPUT_ORDER,
    NOT_EVALUATED,
    assess,
)


def score(**kwargs):
    """assess() with this project's real configured weights, not test values.

    Deliberate: a test with invented weights would pass while the shipped
    numbers inverted the stated rule.
    """
    defaults = dict(
        report_count=0,
        organisation_type="citizen",
        evidence_count=0,
        confirmation_count=0,
        officer_attested=False,
        weights=Config.CREDIBILITY_WEIGHTS,
        submitter_weights=Config.SUBMITTER_WEIGHTS,
        promotion_min_reports=Config.PROMOTION_MIN_REPORTS,
        evidence_for_full_mark=Config.EVIDENCE_FOR_FULL_MARK,
        confirmations_for_full_mark=Config.CONFIRMATIONS_FOR_FULL_MARK,
    )
    defaults.update(kwargs)
    return assess(**defaults)


def test_the_rule_this_file_states_in_words_holds_in_arithmetic():
    """CLAUDE.md: "a lone, well-evidenced report from a PRI/ULB submitter can
    outrank forty thin anonymous ones."

    Tested in its HARSHEST reading, where all forty corroborated each other too.
    If a future weight change inverts this, the prose and the code have drifted
    and one of them is lying to a judge."""
    lone = score(report_count=1, organisation_type="ulb", evidence_count=3)
    forty = score(report_count=40, organisation_type="citizen", confirmation_count=40)
    assert lone.score > forty.score, (lone.score, forty.score)


def test_a_cluster_led_weighting_is_rejected_not_merely_disliked():
    """Recorded because it will be proposed again: letting the numbers lead
    INVERTS the stated rule. Kept as a check so the reason survives."""
    cluster_led = {
        "cluster_size": 0.30, "submitter_channel": 0.20, "evidence": 0.15,
        "community": 0.20, "officer": 0.10, "ai_content_check": 0.05,
    }
    lone = score(report_count=1, organisation_type="ulb", evidence_count=3,
                 weights=cluster_led)
    forty = score(report_count=40, organisation_type="citizen",
                  confirmation_count=40, weights=cluster_led)
    assert lone.score < forty.score, "the inversion this weighting causes has gone"


def test_not_evaluated_is_left_out_rather_than_counted_as_zero():
    """The divisor is the weight of what was ANSWERED. Counting a missing check
    as zero would punish a report for something nobody ran."""
    result = score(report_count=6, evidence_count=3, confirmation_count=3)
    # ai_content_check is always absent, so it must not drag the score down
    assert result.score > 0.0
    ai = next(i for i in result.inputs if i.key == "ai_content_check")
    assert ai.value is None
    assert ai.detail == NOT_EVALUATED
    # every other input answered here, so the divisor excludes ai and officer
    answered = {i.key for i in result.counted}
    assert "ai_content_check" not in answered and "officer" not in answered


def test_the_officer_tick_can_only_ever_raise_the_score():
    """Decision 2: an officer's verification adds weight and NEVER withholds
    permission. If attesting could lower a score, an officer would be gating."""
    without = score(report_count=6, evidence_count=3, confirmation_count=3)
    with_tick = score(report_count=6, evidence_count=3, confirmation_count=3,
                      officer_attested=True)
    assert with_tick.score > without.score


def test_an_unanswered_officer_is_absent_not_zero():
    """Zero would claim an officer inspected and found nothing — a different
    statement, and one nobody made."""
    officer = next(i for i in score().inputs if i.key == "officer")
    assert officer.value is None


def test_every_figure_carries_the_count_behind_it():
    """"Show the reason, not just the result." A screen must be able to print
    the fact beside the figure without computing anything itself."""
    result = score(report_count=4, evidence_count=2, confirmation_count=1,
                   organisation_type="ulb")
    detail = {i.key: i.detail for i in result.inputs}
    assert "4 of 6" in detail["cluster_size"]
    assert "2 attached" in detail["evidence"]
    assert "1 said it" in detail["community"]
    assert "urban local body" in detail["submitter_channel"]


def test_a_count_past_the_full_mark_is_not_worth_more_than_full_marks():
    at = score(report_count=6, evidence_count=3, confirmation_count=3)
    way_past = score(report_count=600, evidence_count=300, confirmation_count=300)
    assert at.score == way_past.score


def test_who_reported_it_is_ordered_the_way_the_design_says():
    """A government department outranks a local body outranks a citizen. If
    this order ever flips, the whole submitter-channel input is backwards."""
    citizen = score(organisation_type="citizen").inputs[1].value
    ulb = score(organisation_type="ulb").inputs[1].value
    dept = score(organisation_type="department").inputs[1].value
    assert citizen < ulb < dept


def test_an_unknown_account_type_scores_LOWEST_not_highest():
    """THE BUG THIS TEST USED TO MISS, and the reason it missed it.

    It asserted only `value is None` — and passed, for months of edits, while
    an unrecognised account type scored 1.0000: the maximum, tying a government
    department and beating every citizen and local-body report.

    The flaw was in the reasoning, not the arithmetic. **Dropping an input from
    a weighted mean is neutral ONLY when that input's value equals the mean.**
    `citizen` is 0.25, far below it, so dropping it RAISED the score. That is
    also why dropping `officer` (1.0) is safe and required: its absence can only
    lower the score, which is what decision 2 demands.

    So this now asserts the SCORE, not the shape of one field. A role nobody has
    weighted must never outrank one that has been."""
    common = dict(report_count=6, evidence_count=3, confirmation_count=3)
    unknown = score(organisation_type="ngo_we_added_later", **common).score
    citizen = score(organisation_type="citizen", **common).score
    department = score(organisation_type="department", **common).score
    assert unknown == citizen, "an unrecognised type is counted at the lowest trust"
    assert unknown < department, "it must never tie or beat a government department"
    # and it says so, rather than passing itself off as a known channel
    field = next(
        i for i in score(organisation_type="ngo_we_added_later").inputs
        if i.key == "submitter_channel"
    )
    assert "do not recognise" in field.detail


def test_a_report_with_nothing_behind_it_scores_low_but_is_never_refused():
    """Q6: every report is accepted. The score sorts; it does not gate. There
    is no threshold in this module and no way for it to reject anything."""
    nothing = score()
    assert 0.0 <= nothing.score < 0.3
    assert nothing.inputs, "the working is shown even when the score is low"


def test_all_six_inputs_are_always_present_in_a_stable_order():
    """The screen shows six rows every time. An input that vanished when it had
    no answer would hide the not-evaluated state that is the point."""
    result = score()
    assert [i.key for i in result.inputs] == list(INPUT_ORDER)
    assert len(result.inputs) == 6


def test_the_configured_weights_still_sum_to_one():
    """Not arithmetic decoration: the divisor is a SUBSET of these, so if they
    stop summing to 1 the fully-answered score stops meaning "out of one"."""
    assert round(sum(Config.CREDIBILITY_WEIGHTS.values()), 9) == 1.0
    assert set(Config.CREDIBILITY_WEIGHTS) == set(INPUT_ORDER)


def main() -> int:
    checks = [
        test_the_rule_this_file_states_in_words_holds_in_arithmetic,
        test_a_cluster_led_weighting_is_rejected_not_merely_disliked,
        test_not_evaluated_is_left_out_rather_than_counted_as_zero,
        test_the_officer_tick_can_only_ever_raise_the_score,
        test_an_unanswered_officer_is_absent_not_zero,
        test_every_figure_carries_the_count_behind_it,
        test_a_count_past_the_full_mark_is_not_worth_more_than_full_marks,
        test_who_reported_it_is_ordered_the_way_the_design_says,
        test_an_unknown_account_type_scores_LOWEST_not_highest,
        test_a_report_with_nothing_behind_it_scores_low_but_is_never_refused,
        test_all_six_inputs_are_always_present_in_a_stable_order,
        test_the_configured_weights_still_sum_to_one,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
