"""Routing's checks — a challenge to the institutions that fit it.

Run:  .venv\\Scripts\\python tests\\test_routing.py

No network, no database, no app, no .env.

TWO FAILURES HERE ARE SILENT AND BOTH COST THE DEMO ITS BEST BEAT: a
profile-less row winning a challenge it has nothing to do with, and a tie being
split on embedding noise so a college disappears from a list it belongs on.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.services import routing  # noqa: E402
from app.services.matching import Match  # noqa: E402


def row(id_, institution_id, name, text, embedding, level="department", spec=None):
    return routing.CapabilityRow(
        id=id_, institution_id=institution_id, name=name, level=level,
        specialisations=spec, capability_text=text, embedding=embedding,
    )


def match(group_id, score):
    return Match(group_id=group_id, matched_id=group_id, matched_label="x",
                 matched_level="department", score=score, band="strong match",
                 reason="x", rank=1)


def test_a_row_with_no_capability_text_is_never_a_candidate():
    """DECISION 40, and it was measured: bare names like "Institute Industry
    Cell" WON challenges, because a short generic string embeds to a vector
    that is mediocre-but-not-terrible against everything — which beats a
    specific department that is genuinely unrelated."""
    rows = [
        row(1, 1, "Institute Industry Cell", "", [0.5, 0.5]),
        row(2, 1, "Incubation Centre", "   ", [0.5, 0.5]),
        row(3, 1, "Civil Engineering", "structures, concrete, foundations", [1.0, 0.0]),
        row(4, 2, "Nothing", None, [0.5, 0.5]),
    ]
    candidates = routing.candidates_from(rows)
    assert [c.id for c in candidates] == [3]


def test_an_institution_is_ranked_once_on_its_best_department():
    """A college publishes many rows and takes one place in the list."""
    rows = [
        row(1, 7, "Mechanical Engineering", "machines", [0.0, 1.0]),
        row(2, 7, "Civil Engineering", "structures", [1.0, 0.0]),
        row(3, 9, "Civil Engineering", "structures", [1.0, 0.0]),
    ]
    matches = routing.rank_institutions([1.0, 0.0], rows)
    assert len(matches) == 2, "one row per institution"
    assert matches[0].matched_label == "Civil Engineering"


def test_the_reason_states_the_level_it_matched_at():
    """An honest reason beats a confident one: "programme level" and
    "department level" deserve different weight from the admin deciding
    whether to enter a team."""
    rows = [row(1, 1, "Civil Engineering", "structures", [1.0, 0.0],
                level="programme", spec="Structural | Geotechnical")]
    reason = routing.rank_institutions([1.0, 0.0], rows)[0].reason
    assert "programme level" in reason
    assert "Structural" in reason, "specialisations reach the reason sentence"


def test_a_tie_is_not_split_by_embedding_noise():
    """MEASURED: four capability rows with BYTE-IDENTICAL text scored
    0.2827 / 0.2827 / 0.2820 / 0.2820 because they were embedded in different
    batches. Rounding to four decimals, or comparing with ==, drops two
    colleges off a list they belong on — and that is the seeded school-safety
    beat destroyed."""
    noisy = [match(1, 0.2827), match(2, 0.2827), match(3, 0.2820), match(4, 0.2820)]
    assert routing.is_tie(noisy)
    assert len(routing.tied_leaders(noisy)) == 4


def test_a_real_difference_is_never_called_a_tie():
    """The tolerance must be far below the measured gap between institutions
    that genuinely fit and those that do not (0.0347)."""
    clear = [match(1, 0.3830), match(2, 0.1782), match(3, 0.1613)]
    assert not routing.is_tie(clear)
    assert routing.tied_leaders(clear) == []
    assert routing.TIE_TOLERANCE < 0.0347 / 10


def test_is_tie_and_tied_leaders_can_never_disagree():
    """They did: is_tie looked at the top TWO while tied_leaders looked at all,
    so a screen could announce a tie and then list one college."""
    for scores in ([0.5], [0.5, 0.4], [0.5, 0.5, 0.3], [0.5, 0.5, 0.5]):
        ms = [match(i, s) for i, s in enumerate(scores)]
        assert routing.is_tie(ms) == bool(routing.tied_leaders(ms)), scores


def test_a_single_match_is_not_a_tie_with_itself():
    assert not routing.is_tie([match(1, 0.5)])
    assert routing.tied_leaders([match(1, 0.5)]) == []


def test_no_limit_returns_every_institution():
    """DECISION 47: the "Suggested for you" tab passes NO limit. Passing
    MAX_CANDIDATES (3) would render three of the seeded four-way tie and
    silently destroy the beat the tie exists to create."""
    rows = [row(i, i, "Civil Engineering", "structures", [1.0, 0.0]) for i in range(1, 5)]
    assert len(routing.rank_institutions([1.0, 0.0], rows)) == 4
    assert len(routing.rank_institutions([1.0, 0.0], rows, limit=3)) == 3


def test_an_unanalysed_challenge_ranks_nobody():
    """A challenge with no embedding must not produce a confident list."""
    rows = [row(1, 1, "Civil Engineering", "structures", [1.0, 0.0])]
    assert routing.rank_institutions(None, rows) == []
    assert routing.rank_institutions([0.0, 0.0], rows) == []


def main() -> int:
    checks = [
        test_a_row_with_no_capability_text_is_never_a_candidate,
        test_an_institution_is_ranked_once_on_its_best_department,
        test_the_reason_states_the_level_it_matched_at,
        test_a_tie_is_not_split_by_embedding_noise,
        test_a_real_difference_is_never_called_a_tie,
        test_is_tie_and_tied_leaders_can_never_disagree,
        test_a_single_match_is_not_a_tie_with_itself,
        test_no_limit_returns_every_institution,
        test_an_unanalysed_challenge_ranks_nobody,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
