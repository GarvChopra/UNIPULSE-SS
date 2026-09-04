"""matching.py applied to one job: a challenge -> the institutions that fit it.

NO FLASK IMPORT (architecture Rule 1). The caller queries; this shapes rows into
Candidates, calls the engine, and hands back Matches.

THIS IS THE FIRST OF THE ENGINE'S TWO CONSUMERS. The second is gaps.py, which
does the same thing with a proposal's declared gaps against partner profiles.
That is why the grouping and the tie handling live in matching.py and not here:
they are needed twice, and the second consumer is scheduled, not imagined.

WHAT THIS ANSWERS, AND WHAT IT REFUSES TO ANSWER (decision 42):

    "Does this college have a discipline that fits?"      <- yes, it answers this
    "Which college is BEST at it?"                        <- no, and never will

Capability text is authored per DISCIPLINE, not per institution, so four
colleges with Civil Engineering tie to four decimal places. That was the
deliberate trade for fairness — a college cannot rank higher for having a
better-written website — and it is the same reasoning as Q3, where proposals are
never ranked because no honest mechanism exists. A TIE IS NOT A FAILURE. A tie
is the argument for the open board.

ROUTING RECOMMENDS; IT DOES NOT ALLOCATE (decision 5, restored by decision 46).
The order here changes what a college sees FIRST in its own queue. It hides
nothing from anyone: every institution sees every open challenge. Nothing in
this file may ever decide who is allowed to see a challenge.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from .matching import Candidate, Match, rank


@dataclass(frozen=True)
class CapabilityRow:
    """One institution capability, as the caller reads it out of the database."""

    id: int
    institution_id: int
    name: str
    level: str
    specialisations: str | None
    capability_text: str | None
    embedding: Sequence[float] | None


def candidates_from(rows: Iterable[CapabilityRow]) -> list[Candidate]:
    """Turn capability rows into engine candidates, DROPPING the profile-less.

    DECISION 40, AND IT WAS MEASURED RATHER THAN ARGUED. A row with no
    capability text must not be a routing candidate at all. Bare names like
    "Institute Industry Cell" and "Incubation Centre" were WINNING challenges,
    because a short generic string embeds to a vector that is
    mediocre-but-not-terrible against everything — which beats a specific
    department that is genuinely unrelated. Excluding the 18 profile-less rows
    changed challenge 2's runner-up from "Incubation Centre" to a real
    department and doubled the winner's lead.

    They are DROPPED, not scored zero, on the same principle rank() already
    applies to a missing embedding: zero would claim they were compared and
    found unrelated. They were never eligible to be compared.
    """
    out = []
    for row in rows:
        if not row.capability_text or not row.capability_text.strip():
            continue
        out.append(
            Candidate(
                id=row.id,
                # The INSTITUTION is what gets ranked; the capability row is
                # what matched. One college, many departments, one place in the
                # list — on its best department.
                group_id=row.institution_id,
                label=row.name,
                level=row.level,
                # Feeds the reason sentence: "Civil Engineering — Geotechnical,
                # Geomatics" tells an admin more than a bare department name,
                # and the reason is decision support for a human.
                detail=(row.specialisations or "").strip(),
                embedding=row.embedding,
            )
        )
    return out


def rank_institutions(
    challenge_embedding: Sequence[float] | None,
    rows: Iterable[CapabilityRow],
    *,
    high: float | None = None,
    medium: float | None = None,
    limit: int | None = None,
) -> list[Match]:
    """Rank institutions for one challenge. Best first, one row per college.

    `limit` IS FOR DISPLAY ONLY — how many to show at the top of a college's
    own list. It must NEVER be used to decide who can see a challenge.

    DECISION 47'S WARNING, WHICH IS THE ONE THING MOST LIKELY TO GO WRONG HERE:
    the seeded school-safety challenge is a deliberate FOUR-WAY TIE at 0.2822.
    Passing MAX_CANDIDATES (3) to the "Suggested for you" tab would render three
    of the four and silently destroy the beat that tie exists to create. THAT
    TAB PASSES NO LIMIT.
    """
    return rank(
        challenge_embedding,
        candidates_from(rows),
        high=high,
        medium=medium,
        limit=limit,
    )


# HOW CLOSE COUNTS AS TIED. MEASURED, not chosen for looking round.
#
# Cohere does not return identical vectors for identical text across calls. The
# four seeded Civil Engineering rows carry BYTE-IDENTICAL capability text — one
# sha256 between them — and still score 0.2827 / 0.2827 / 0.2820 / 0.2820
# against the school-safety challenge, because they were embedded in different
# batches. Their vectors are 0.99988 to 1.000000 similar to each other.
#
#   observed noise between identical texts   0.0007
#   gap between fitting and non-fitting      0.0347   (decision 47, measured)
#
# 0.002 sits an order of magnitude above the noise and seventeen times below the
# real gap, so it can absorb a batching artefact and can never merge a genuinely
# different institution into a tie. Comparing with `==`, or rounding to four
# decimals, splits colleges on an accident of batching — which is precisely why
# decision 46 removed the first-refusal window.
TIE_TOLERANCE = 0.002


def tied_leaders(matches: list[Match], tolerance: float = TIE_TOLERANCE) -> list[Match]:
    """Everyone within `tolerance` of the top score. Empty if the leader is alone.

    A tie is worth SAYING on screen: "nobody is the obvious choice, and three
    colleges entered teams anyway" is decision 4 made visible rather than
    asserted, and it is the whole point of the seeded school-safety challenge.
    """
    if len(matches) < 2:
        return []
    top = matches[0].score
    leaders = [m for m in matches if abs(top - m.score) <= tolerance]
    return leaders if len(leaders) > 1 else []


def is_tie(matches: list[Match], tolerance: float = TIE_TOLERANCE) -> bool:
    """Is the top score shared?

    DERIVED FROM tied_leaders SO THE TWO CANNOT DISAGREE. They did: is_tie
    looked at the top two while tied_leaders looked at all of them, so a screen
    could say "these are tied" and then list a single college.
    """
    return bool(tied_leaders(matches, tolerance))
