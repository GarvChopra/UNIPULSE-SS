"""gaps.py's checks — the engine's second consumer, both pivots.

Run:  .venv\\Scripts\\python tests\\test_gaps.py

No network, no database, no app, no .env.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.services import gaps  # noqa: E402
from app.services.matching import LEVEL_NOTE  # noqa: E402


def test_rank_partners_for_one_proposal():
    rows = [
        gaps.PartnerRow(1, "Acme Sensors", "industry", [1.0, 0.0]),
        gaps.PartnerRow(2, "Rural Bank Foundation", "csr_organisation", [0.0, 1.0]),
    ]
    matches = gaps.rank_partners([1.0, 0.0], rows)
    assert [m.matched_id for m in matches] == [1, 2]
    assert matches[0].score > matches[1].score


def test_rank_proposals_for_one_partner():
    rows = [
        gaps.ProposalRow(1, "Groundwater sensors", "no field drilling rig", [1.0, 0.0]),
        gaps.ProposalRow(2, "School safety survey", "no drone", [0.0, 1.0]),
    ]
    matches = gaps.rank_proposals([1.0, 0.0], rows)
    assert [m.matched_id for m in matches] == [1, 2]


def test_the_same_pair_scores_the_same_either_pivot():
    """The whole point of the module docstring: cosine similarity does not
    care which side is the "query" argument."""
    partner = gaps.PartnerRow(1, "Acme Sensors", "industry", [0.8, 0.6])
    proposal = gaps.ProposalRow(1, "Groundwater sensors", "no rig", [0.6, 0.8])

    from_proposal = gaps.rank_partners(proposal.embedding, [partner])[0].score
    from_partner = gaps.rank_proposals(partner.embedding, [proposal])[0].score
    assert abs(from_proposal - from_partner) < 1e-9


def test_an_unembedded_proposal_or_partner_ranks_nobody():
    rows = [gaps.PartnerRow(1, "Acme Sensors", "industry", [1.0, 0.0])]
    assert gaps.rank_partners(None, rows) == []
    assert gaps.rank_partners([0.0, 0.0], rows) == []

    proposals = [gaps.ProposalRow(1, "Groundwater sensors", "no rig", None)]
    assert gaps.rank_partners([1.0, 0.0], []) == []
    assert gaps.rank_proposals([1.0, 0.0], proposals) == []


def test_the_reason_reads_like_a_sentence_not_a_school_level():
    """decision 39/42's LEVEL_NOTE escape hatch, extended for a domain with no
    granularity concept — must not silently fall back to "an unstated level"."""
    for level in (gaps.PARTNER_LEVEL, gaps.PROPOSAL_LEVEL):
        assert level in LEVEL_NOTE
        assert "level" not in LEVEL_NOTE[level] or "school" not in LEVEL_NOTE[level]

    partner_reason = gaps.rank_partners(
        [1.0, 0.0], [gaps.PartnerRow(1, "Acme Sensors", "industry", [1.0, 0.0])]
    )[0].reason
    assert "Acme Sensors" in partner_reason
    assert "industry" in partner_reason


def main() -> int:
    checks = [
        test_rank_partners_for_one_proposal,
        test_rank_proposals_for_one_partner,
        test_the_same_pair_scores_the_same_either_pivot,
        test_an_unembedded_proposal_or_partner_ranks_nobody,
        test_the_reason_reads_like_a_sentence_not_a_school_level,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
