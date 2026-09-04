"""Intake's checks — classification and the duplicate question. Slice 1.

Run:  .venv\\Scripts\\python tests\\test_intake.py

No network, no database, no app, no .env.

Both modules fail SILENTLY when they fail. A classifier that picks the wrong
domain still returns a domain, and the dashboard's domain split then counts it.
A duplicate check that never fires just sends the reporter onward as though
nothing similar existed — which is how the seeded six-report cluster nearly
reached the demo with no embeddings at all.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.services import duplicates  # noqa: E402
from app.services.classification import (  # noqa: E402
    AMBIGUOUS_MARGIN,
    classify,
)
from app.services.matching import Candidate, has_vector  # noqa: E402


def vec(*values: float) -> list[float]:
    """A short vector. Cosine similarity does not care about the width here."""
    return list(values)


def domain(id_: int, name: str, embedding) -> Candidate:
    return Candidate(
        id=id_, group_id=id_, label=name, level="domain", detail="",
        embedding=embedding,
    )


def report(id_: int, embedding, text: str = "a report",
           metres: float | None = None) -> duplicates.NearbyReport:
    return duplicates.NearbyReport(
        id=id_, raw_text=text, photo_path=None,
        embedding=embedding, metres_away=metres,
    )


# ── has_vector: the guard that a unit test alone would never have caught ─────

def test_a_missing_or_empty_vector_is_not_a_vector():
    assert has_vector(None) is False
    assert has_vector([]) is False
    # All zeros: never meaningfully compared, so absent rather than "unrelated".
    assert has_vector([0.0, 0.0, 0.0]) is False
    assert has_vector([0.0, 0.1]) is True


def test_has_vector_survives_a_numpy_style_array():
    """THE BUG THIS FUNCTION EXISTS FOR.

    pgvector returns a numpy array, and `not array` raises ValueError rather
    than returning a bool. Every caller wrote the obvious `if not embedding`,
    every unit test passed a list, and the whole thing broke on the first row
    read out of the database. A stand-in that raises the same way pins it
    without adding numpy, which is not in the stack table.
    """

    class ArrayLike(list):
        def __bool__(self):
            raise ValueError(
                "The truth value of an array with more than one element is ambiguous."
            )

    # The point is that this does not raise.
    assert has_vector(ArrayLike([0.1, 0.2])) is True
    assert has_vector(ArrayLike([0.0, 0.0])) is False


# ── Classification ───────────────────────────────────────────────────────────

def test_the_closest_domain_wins():
    result = classify(
        vec(1.0, 0.0, 0.0),
        [
            domain(1, "Education", vec(0.9, 0.1, 0.0)),
            domain(2, "Agriculture", vec(0.0, 1.0, 0.0)),
        ],
    )
    assert result.domain_id == 1
    assert result.domain_name == "Education"
    assert result.is_decided
    assert "Education" in result.reason


def test_two_domains_too_close_are_not_separated():
    """A report about a school BUILDING is genuinely education and urban
    development. Picking one on the fourth decimal place is a fabricated
    certainty; saying "a person should choose" is the honest answer."""
    result = classify(
        vec(1.0, 0.0),
        [
            domain(1, "Education", vec(1.0, 0.0)),
            domain(2, "Urban development", vec(1.0, 0.0)),
        ],
    )
    assert result.domain_id is None
    assert not result.is_decided
    assert "Too close to call" in result.reason
    # It still reports what it saw. The screen can say which two.
    assert result.runner_up_name is not None


def test_a_clear_winner_just_outside_the_margin_is_decided():
    """The margin must not be so wide that it refuses obvious cases."""
    clear = classify(
        vec(1.0, 0.0),
        [domain(1, "A", vec(1.0, 0.0)), domain(2, "B", vec(0.0, 1.0))],
    )
    assert clear.is_decided
    # And the margin is what separates the two cases, not luck.
    assert clear.score - clear.runner_up_score > AMBIGUOUS_MARGIN


def test_a_report_with_no_embedding_is_never_given_a_domain():
    result = classify(None, [domain(1, "Education", vec(1.0, 0.0))])
    assert result.domain_id is None
    assert "not been analysed" in result.reason


def test_a_domain_with_no_embedding_is_skipped_not_scored_zero():
    """Scoring it zero would claim it was compared and found unrelated."""
    result = classify(
        vec(1.0, 0.0),
        [domain(1, "Education", None), domain(2, "Agriculture", vec(0.0, 1.0))],
    )
    assert result.domain_id == 2


def test_no_embedded_domains_at_all_says_so_rather_than_guessing():
    result = classify(vec(1.0, 0.0), [domain(1, "Education", None)])
    assert result.domain_id is None
    assert "topic descriptions" in result.reason


def test_identical_scores_resolve_the_same_way_every_run():
    """Without the id tiebreak two domains could swap between page loads with
    nothing having changed, which reads as the platform being unstable."""
    domains = [domain(7, "Later", vec(1.0, 0.0)), domain(3, "Earlier", vec(1.0, 0.0))]
    first = classify(vec(1.0, 0.0), domains)
    second = classify(vec(1.0, 0.0), list(reversed(domains)))
    assert first.reason == second.reason


# ── The duplicate question ───────────────────────────────────────────────────

def test_a_close_report_is_offered_for_confirmation():
    match = duplicates.near_match(
        vec(1.0, 0.0), [report(1, vec(1.0, 0.0))]
    )
    assert match is not None
    assert match.report.id == 1
    assert match.similarity >= duplicates.ASK_ABOVE


def test_an_unrelated_report_is_not_worth_interrupting_someone_about():
    assert duplicates.near_match(vec(1.0, 0.0), [report(1, vec(0.0, 1.0))]) is None


def test_only_the_single_closest_is_returned():
    """One question a person answers by looking at one photograph — never a
    disambiguation task at the moment they are trying to report a problem."""
    match = duplicates.near_match(
        vec(1.0, 0.0),
        [report(1, vec(0.90, 0.44)), report(2, vec(1.0, 0.0)), report(3, vec(0.95, 0.3))],
    )
    assert match is not None and match.report.id == 2


def test_a_report_with_no_embedding_asks_nobody_anything():
    assert duplicates.near_match(None, [report(1, vec(1.0, 0.0))]) is None
    assert duplicates.near_match(vec(1.0, 0.0), [report(1, None)]) is None


def test_the_threshold_is_a_floor_on_asking_not_a_claim_about_truth():
    """The measured same-problem range OVERLAPS the different-problem range
    across languages (0.3090 to 0.6848 against 0.3042 to 0.3452), so no value
    here separates duplicate from not. It must stay below the measured live
    duplicate and above the measured controls — which is the weaker, achievable
    claim the comment in duplicates.py makes."""
    assert 0.3452 < duplicates.ASK_ABOVE < 0.6155


def test_the_reason_claims_no_distance_it_did_not_measure():
    """The exact spot is OPTIONAL on screen 3, so most pairs have no distance.
    A "200 metres away" on a pair where nobody shared a location would be a
    number with nothing behind it."""
    match = duplicates.near_match(vec(1.0, 0.0), [report(1, vec(1.0, 0.0))])
    assert match is not None
    assert "metre" not in match.reason
    assert "same place" in match.reason


def test_a_measured_distance_is_stated_and_rounded():
    """Rounded to 50m: reading "192 metres" off a phone claims a precision
    consumer GPS does not have, and the reporter only needs to know whether it
    is the same wall."""
    match = duplicates.near_match(
        vec(1.0, 0.0), [report(1, vec(1.0, 0.0), metres=192.6)]
    )
    assert match is not None
    assert "200 metres away" in match.reason


def test_a_few_metres_reads_as_the_same_spot_not_as_a_figure():
    match = duplicates.near_match(
        vec(1.0, 0.0), [report(1, vec(1.0, 0.0), metres=12.0)]
    )
    assert match is not None
    assert "almost the same spot" in match.reason
    assert "metres away" not in match.reason


def test_zero_metres_is_never_confused_with_no_measurement():
    """0.0 and None are different answers: one says "the same point", the other
    says "nobody gave a location". Treating them alike is the kind of falsy
    mistake that silently turns a missing value into a confident one."""
    measured = duplicates.near_match(
        vec(1.0, 0.0), [report(1, vec(1.0, 0.0), metres=0.0)]
    )
    unmeasured = duplicates.near_match(
        vec(1.0, 0.0), [report(1, vec(1.0, 0.0), metres=None)]
    )
    assert measured is not None and unmeasured is not None
    assert measured.reason != unmeasured.reason
    assert "almost the same spot" in measured.reason


def main() -> int:
    checks = [
        test_a_missing_or_empty_vector_is_not_a_vector,
        test_has_vector_survives_a_numpy_style_array,
        test_the_closest_domain_wins,
        test_two_domains_too_close_are_not_separated,
        test_a_clear_winner_just_outside_the_margin_is_decided,
        test_a_report_with_no_embedding_is_never_given_a_domain,
        test_a_domain_with_no_embedding_is_skipped_not_scored_zero,
        test_no_embedded_domains_at_all_says_so_rather_than_guessing,
        test_identical_scores_resolve_the_same_way_every_run,
        test_a_close_report_is_offered_for_confirmation,
        test_an_unrelated_report_is_not_worth_interrupting_someone_about,
        test_only_the_single_closest_is_returned,
        test_a_report_with_no_embedding_asks_nobody_anything,
        test_the_threshold_is_a_floor_on_asking_not_a_claim_about_truth,
        test_the_reason_claims_no_distance_it_did_not_measure,
        test_a_measured_distance_is_stated_and_rounded,
        test_a_few_metres_reads_as_the_same_spot_not_as_a_figure,
        test_zero_metres_is_never_confused_with_no_measurement,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
