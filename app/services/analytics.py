"""Screen 15's Analytics tab: turning counts into figures that never overstate.

NO FLASK IMPORT (architecture Rule 1). The route runs the GROUP BY queries; this
decides how a count is PHRASED — and in particular where a figure honestly reads
"awaiting data" or "none recorded yet" rather than a 0 dressed up as a measured
result. Every headline number on that screen goes through one of these four
functions, and every one is testable with no database.

PS component 6 names the fields verbatim: "challenge submissions, university
participation, industry collaborations, thematic trends, project completion
rates, innovation outcomes, patents, startups created, and community impact".
The route counts them from real rows; nothing here or there is stored.
"""

from __future__ import annotations

from dataclasses import dataclass

# Said in the place the number would have been — the integrity stance, visible.
AWAITING = "awaiting data"
NONE_YET = "none recorded yet"


@dataclass(frozen=True)
class Figure:
    """A headline number, plus whether it should read as unresolved.

    `awaiting` drives the amber spine and pairs with the word on screen — colour
    is never the only signal. It means "there is nothing behind this yet", never
    "work is in progress".
    """

    text: str
    awaiting: bool


def tally(n: int) -> Figure:
    """A plain count. Zero is a real answer here — zero reports is zero reports."""
    return Figure(str(n), False)


def recorded(n: int) -> Figure:
    """A count where zero means "nobody has filed one", not "we measured nought".
    The PS names patents and startups as fields; an empty field is honestly empty."""
    return Figure(NONE_YET, True) if n == 0 else Figure(str(n), False)


def completion(done: int, total: int) -> Figure:
    """Milestone progress. 0 of 0 is a project with no plan set — not 0%, not 100%."""
    if total == 0:
        return Figure("no milestones set yet", True)
    return Figure(f"{done} of {total} milestones done", False)


def impact(outcomes_by_status: dict[str, int]) -> Figure:
    """Community impact. Outcomes are never auto-verified (invariant): impact
    reads "awaiting data" until a project carries a verified before/after
    outcome, however far its milestones have run."""
    verified = outcomes_by_status.get("verified", 0)
    if verified:
        return Figure(f"{verified} verified", False)
    return Figure(AWAITING, True)
