"""matching.py applied to the engine's SECOND consumer (decision 8): a
proposal's declared gaps <-> partner profiles.

NO FLASK IMPORT (architecture Rule 1).

THE COMPARISON IS ONE PAIR OF VECTORS EITHER WAY; ONLY THE SORT AXIS CHANGES.
Cosine similarity does not care which side is passed as the "query" argument —
only which embedding TYPE each vector was built with (decision 52), and that
was fixed for good the moment it was embedded: a proposal's declared gaps is
"the thing being matched" (input_type=search_query, same as a challenge); a
partner's capability_text is "the thing being searched against"
(input_type=search_document, already true of Partner). So the same score pair
serves two screens by swapping which side is the pivot:

    rank_partners(proposal.embedding, partner rows)   for ONE proposal: which
                                                        partners fit (decision
                                                        8's own framing; no
                                                        screen assigns this yet)
    rank_proposals(partner.embedding, proposal rows)   for ONE partner
                                                        (screen 12): which
                                                        proposals fit
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from .matching import Candidate, Match, rank

PARTNER_LEVEL = "partner_profile"
PROPOSAL_LEVEL = "proposal_gaps"


@dataclass(frozen=True)
class PartnerRow:
    id: int
    name: str
    partner_type: str
    embedding: Sequence[float] | None


@dataclass(frozen=True)
class ProposalRow:
    id: int
    title: str
    declared_gaps: str | None
    embedding: Sequence[float] | None


def rank_partners(
    proposal_embedding: Sequence[float] | None,
    rows: Iterable[PartnerRow],
    *,
    high: float | None = None,
    medium: float | None = None,
    limit: int | None = None,
) -> list[Match]:
    """For one proposal's declared gaps: which partners fit."""
    candidates = [
        Candidate(id=r.id, group_id=r.id, label=r.name, level=PARTNER_LEVEL,
                  detail=r.partner_type.replace("_", " "), embedding=r.embedding)
        for r in rows
    ]
    return rank(proposal_embedding, candidates, high=high, medium=medium, limit=limit)


def rank_proposals(
    partner_embedding: Sequence[float] | None,
    rows: Iterable[ProposalRow],
    *,
    high: float | None = None,
    medium: float | None = None,
    limit: int | None = None,
) -> list[Match]:
    """For one partner's profile: which proposals fit. Same comparison as
    rank_partners, opposite pivot (see module docstring)."""
    candidates = [
        Candidate(id=r.id, group_id=r.id, label=r.title, level=PROPOSAL_LEVEL,
                  detail=(r.declared_gaps or "").strip()[:140], embedding=r.embedding)
        for r in rows
    ]
    return rank(partner_embedding, candidates, high=high, medium=medium, limit=limit)
