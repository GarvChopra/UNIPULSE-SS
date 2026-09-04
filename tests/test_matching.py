"""The engine's checks. No network, no database, no app, no .env.

Run:  .venv\\Scripts\\python tests\\test_matching.py

This is the module the whole demo turns on, and every failure it can have is
silent: a flipped search direction, an uncalibrated cut-off presented as a
confidence, an unstable sort. None of them raises.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.constants import (  # noqa: E402
    EMBED_DIMENSION,
    INPUT_TYPE_DOCUMENT,
    INPUT_TYPE_QUERY,
)
from app.services.matching import (  # noqa: E402
    BAND_POSSIBLE,
    BAND_STRONG,
    BAND_UNCALIBRATED,
    BAND_WEAK,
    Candidate,
    band_for,
    cosine_similarity,
    rank,
    reason_for,
)


def c(id_, group, label, level, detail, vec):
    return Candidate(id=id_, group_id=group, label=label, level=level, detail=detail,
                     embedding=vec)


def test_cosine_is_similarity_not_distance() -> None:
    """pgvector's <=> is DISTANCE. Getting this backwards inverts every ranking."""
    assert cosine_similarity([1, 0, 0], [1, 0, 0]) == 1.0
    assert cosine_similarity([1, 0, 0], [0, 1, 0]) == 0.0
    assert round(cosine_similarity([1, 0, 0], [-1, 0, 0]), 10) == -1.0
    # Magnitude must not matter — only direction.
    assert round(cosine_similarity([1, 2, 3], [10, 20, 30]), 10) == 1.0
    assert cosine_similarity([0, 0, 0], [1, 2, 3]) == 0.0


def test_mismatched_widths_raise_rather_than_score() -> None:
    """A 1024 vector compared with a 1536 one must not quietly produce a number."""
    try:
        cosine_similarity([1.0] * 1024, [1.0] * 1536)
    except ValueError:
        return
    raise AssertionError("compared two different widths and returned a score")


def test_uncalibrated_cutoffs_never_claim_a_confidence() -> None:
    """THE INTEGRITY RULE, in code.

    NEVO's 0.88 / 0.72 cite a document that does not exist in that repo, were
    calibrated on Delhi civic text, and sit in a distribution a different vector
    width shifts. Until build step 8 measures ours, no score gets a confident
    word — but it can still be ordered.
    """
    for score in (0.99, 0.5, 0.01):
        assert band_for(score, None, None) == BAND_UNCALIBRATED
        assert band_for(score, 0.88, None) == BAND_UNCALIBRATED
        assert band_for(score, None, 0.72) == BAND_UNCALIBRATED


def test_calibrated_cutoffs_do_label() -> None:
    assert band_for(0.90, 0.88, 0.72) == BAND_STRONG
    assert band_for(0.88, 0.88, 0.72) == BAND_STRONG   # inclusive at the boundary
    assert band_for(0.80, 0.88, 0.72) == BAND_POSSIBLE
    assert band_for(0.72, 0.88, 0.72) == BAND_POSSIBLE
    assert band_for(0.10, 0.88, 0.72) == BAND_WEAK


def test_ranking_works_without_any_cutoff() -> None:
    """Ordering needs no threshold; only labelling does. That distinction is the point."""
    matches = rank([1.0, 0.0], [
        c(1, 10, "Civil Engineering", "department", "Geotechnical", [0.9, 0.1]),
        c(2, 20, "School of Buddhist Studies", "school", "", [0.0, 1.0]),
    ])
    assert [m.group_id for m in matches] == [10, 20]
    assert all(m.band == BAND_UNCALIBRATED for m in matches)
    assert matches[0].rank == 1 and matches[1].rank == 2


def test_one_row_per_institution_its_best_one() -> None:
    """An institution publishes many capability rows and is ranked ONCE, on its best.

    Without grouping, a college with twenty departments would fill the whole
    board and a college with three would never be seen.
    """
    matches = rank([1.0, 0.0], [
        c(1, 10, "Mechanical", "department", "", [0.2, 0.9]),
        c(2, 10, "Civil Engineering", "department", "Geotechnical", [0.95, 0.1]),
        c(3, 10, "Applied Science", "department", "", [0.4, 0.6]),
        c(4, 20, "Biotechnology", "department", "", [0.5, 0.5]),
    ])
    assert len(matches) == 2, "an institution appeared more than once"
    assert matches[0].group_id == 10
    assert matches[0].matched_label == "Civil Engineering", "did not pick the best row"


def test_a_candidate_with_no_embedding_is_skipped_not_scored_zero() -> None:
    """Zero would claim it was compared and found unrelated. It was never compared."""
    matches = rank([1.0, 0.0], [
        c(1, 10, "Civil Engineering", "department", "", [1.0, 0.0]),
        c(2, 20, "Not yet embedded", "department", "", None),
        c(3, 30, "Also not embedded", "department", "", []),
    ])
    assert [m.group_id for m in matches] == [10]


def test_equal_scores_order_the_same_way_every_time() -> None:
    """An unstable sort makes the board reorder between page loads with nothing changed."""
    candidates = [
        c(1, 30, "A", "department", "", [1.0, 0.0]),
        c(2, 10, "B", "department", "", [1.0, 0.0]),
        c(3, 20, "C", "department", "", [1.0, 0.0]),
    ]
    first = [m.group_id for m in rank([1.0, 0.0], candidates)]
    for _ in range(5):
        assert [m.group_id for m in rank([1.0, 0.0], list(reversed(candidates)))] == first


def test_limit_takes_the_top_n() -> None:
    """`limit` is DISPLAY ONLY - it never decides who can see a challenge.

    Decision 46 removed the first-refusal window precisely because a cut-off
    cannot be applied fairly: Cohere returns slightly different vectors for
    identical text across calls, so equal claims cannot be reliably detected.

    THE VECTORS MUST POINT IN DIFFERENT DIRECTIONS. An earlier version of this
    test used [1.0 - i/100, 0.0], which is colinear with the query — and cosine
    ignores magnitude, so all seven scored exactly 1.0. It asserted only the
    slice length, and a sort inverted to ascending would have passed it. This is
    the one place rank has teeth, so the identities are asserted, not the count.
    """
    candidates = [
        c(i, i, f"D{i}", "department", "", [1.0, i / 10]) for i in range(1, 8)
    ]
    scores = {round(cosine_similarity([1.0, 0.0], x.embedding), 6) for x in candidates}
    assert len(scores) == 7, "the candidates must score differently or this proves nothing"

    matches = rank([1.0, 0.0], candidates, limit=3)
    assert [m.group_id for m in matches] == [1, 2, 3], "did not return the three BEST"
    assert [m.rank for m in matches] == [1, 2, 3]
    assert matches[0].score > matches[1].score > matches[2].score


def test_an_unmapped_level_never_reads_as_more_precise() -> None:
    """22% of the real rows use a level that was not in LEVEL_NOTE.

    The old code dropped the note entirely for those, so "Institute Incubation
    Center" read as MORE precise than "Civil Engineering (matched at department
    level)" — inverting the exact signal the sentence exists to carry. Measured
    against the real CSV: centre of excellence (9), cell (8), institute (1).
    """
    for level in ("institute", "cell", "centre of excellence", "faculty", "wing", ""):
        reason = reason_for(c(1, 1, "Some Unit", level, "", [1.0]))
        assert "matched at" in reason, (
            f"level {level!r} produced a reason with no granularity at all: {reason!r}"
        )


def test_inverted_cutoffs_raise_instead_of_labelling_everything_strong() -> None:
    """If calibration writes the two values the wrong way round, every score
    would come back a strong match and BAND_POSSIBLE would be unreachable —
    a confident word with an inverted cut-off behind it, silently."""
    try:
        band_for(0.5, high=0.60, medium=0.80)
    except ValueError:
        return
    raise AssertionError("inverted cut-offs were accepted")


def test_the_best_row_within_an_institution_is_stable() -> None:
    """A SQLAlchemy query without ORDER BY gives no guaranteed row order.

    Without an id tiebreak inside the group, the same institution at the same
    rank and the same score could show "Mechanical" on one page load and
    "Civil Engineering" on the next.
    """
    rows = [
        c(7, 10, "Mechanical", "department", "", [1.0, 0.0]),
        c(3, 10, "Civil Engineering", "department", "Geotechnical", [1.0, 0.0]),
    ]
    first = rank([1.0, 0.0], rows)[0].matched_label
    assert rank([1.0, 0.0], list(reversed(rows)))[0].matched_label == first, (
        "the displayed reason depends on database row order"
    )


def test_an_all_zero_embedding_is_skipped_not_scored_zero() -> None:
    """A corrupt zero vector passes a length check but was never meaningfully
    compared, so scoring it 0.0 would claim it was compared and found unrelated."""
    matches = rank([1.0, 0.0], [
        c(1, 10, "Real", "department", "", [1.0, 0.0]),
        c(2, 20, "Corrupt", "department", "", [0.0, 0.0]),
    ])
    assert [m.group_id for m in matches] == [10]


def test_the_reason_states_the_level_it_matched_at() -> None:
    """The reason is decision support for the admin, not a ranking explanation.

    "Civil Engineering — Geotechnical, Geomatics" and "School of Engineering"
    must not read the same, because one is a precise match and the other is not.
    """
    precise = reason_for(c(1, 1, "Civil Engineering", "department",
                           "Geotechnical, Geomatics", [1.0]))
    assert "Civil Engineering" in precise
    assert "Geotechnical, Geomatics" in precise
    assert "department level" in precise

    vague = reason_for(c(2, 2, "School of Engineering", "school", "", [1.0]))
    assert "less specific" in vague, "a school-level match must admit it is broader"
    assert precise != vague


def test_the_search_direction_constants_are_not_the_same() -> None:
    """Embedding both sides as search_document yields meaningless numbers that
    still look exactly like scores. It never raises, so it is pinned here."""
    assert INPUT_TYPE_QUERY == "search_query"
    assert INPUT_TYPE_DOCUMENT == "search_document"
    assert INPUT_TYPE_QUERY != INPUT_TYPE_DOCUMENT
    assert EMBED_DIMENSION == 1024


def test_the_asymmetric_direction_actually_reaches_cohere() -> None:
    """THE CONSTANTS BEING DIFFERENT PROVES NOTHING ON ITS OWN.

    The catastrophic failure lives in the WIRING: if embed_query passed
    search_document, both sides would land in the same subspace and every score
    would be meaningless while still looking exactly like a score. Nothing
    raises. So the call itself is recorded, with a stub — no network, no
    framework, no key.
    """
    from types import SimpleNamespace

    from app.services import embeddings

    calls = []

    class StubClient:
        def __init__(self, **kwargs):
            pass

        def embed(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(
                embeddings=SimpleNamespace(
                    float_=[[0.1] * EMBED_DIMENSION for _ in kwargs["texts"]]
                )
            )

    real = embeddings.cohere.ClientV2
    embeddings.cohere.ClientV2 = StubClient
    try:
        embeddings.embed_query("a challenge about groundwater", api_key="stub")
        embeddings.embed_documents(["Civil Engineering", "Mechanical"], api_key="stub")
    finally:
        embeddings.cohere.ClientV2 = real

    assert calls[0]["input_type"] == INPUT_TYPE_QUERY, (
        f"embed_query sent {calls[0]['input_type']!r} — the thing being matched must "
        "be a search_query"
    )
    assert calls[1]["input_type"] == INPUT_TYPE_DOCUMENT, (
        f"embed_documents sent {calls[1]['input_type']!r} — the things being searched "
        "against must be search_document"
    )
    # And the dimension is requested, not hoped for (decision 31).
    assert all(call["output_dimension"] == EMBED_DIMENSION for call in calls)
    assert all(call["embedding_types"] == ["float"] for call in calls)


def test_nothing_to_embed_is_not_an_error() -> None:
    """The seeder legitimately has nothing left to do when every row is embedded."""
    from app.services.embeddings import embed_documents

    assert embed_documents([], api_key="stub") == []



def test_a_missing_query_ranks_nothing_rather_than_everything():
    """The candidate side was always guarded; the QUERY side was not. An
    all-zero query scores every candidate 0.0, and an unguarded rank() then
    returns a complete list in group_id order with a band word and a reason on
    every row — a confident answer from a comparison that never happened."""
    rows = [
        Candidate(id=1, group_id=1, label="A", level="department", detail="",
                  embedding=[1.0, 0.0]),
        Candidate(id=2, group_id=2, label="B", level="department", detail="",
                  embedding=[0.0, 1.0]),
    ]
    assert rank([0.0, 0.0], rows) == []
    assert rank(None, rows) == []
    assert rank([], rows) == []
    # and a real query still works
    assert len(rank([1.0, 0.0], rows)) == 2


def main() -> int:
    checks = [
        test_cosine_is_similarity_not_distance,
        test_mismatched_widths_raise_rather_than_score,
        test_uncalibrated_cutoffs_never_claim_a_confidence,
        test_calibrated_cutoffs_do_label,
        test_ranking_works_without_any_cutoff,
        test_one_row_per_institution_its_best_one,
        test_a_candidate_with_no_embedding_is_skipped_not_scored_zero,
        test_equal_scores_order_the_same_way_every_time,
        test_limit_takes_the_top_n,
        test_an_unmapped_level_never_reads_as_more_precise,
        test_inverted_cutoffs_raise_instead_of_labelling_everything_strong,
        test_the_best_row_within_an_institution_is_stable,
        test_an_all_zero_embedding_is_skipped_not_scored_zero,
        test_the_reason_states_the_level_it_matched_at,
        test_the_search_direction_constants_are_not_the_same,
        test_the_asymmetric_direction_actually_reaches_cohere,
        test_nothing_to_embed_is_not_an_error,
        test_a_missing_query_ranks_nothing_rather_than_everything,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
