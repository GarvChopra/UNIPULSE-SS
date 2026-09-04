"""THE matching engine. One engine, two consumers (architecture fact 2).

    challenge            -> ranked institutions   (services/routing.py)
    proposal's gaps      -> ranked partners       (services/gaps.py)

Same problem, different inputs. This module knows NOTHING about challenges,
institutions, proposals or partners: it takes a query vector and candidate rows
and returns scores with a reason. The two thin callers know the domain.

No Flask, no Cohere, no database, no numpy — so the cut-offs can be calibrated
from a script against seeded rows while Neon is asleep. numpy is also simply not
in the stack table; a 1024-wide dot product over eighty candidates is nothing.

THE RULE THIS FILE EXISTS TO KEEP: ordering needs no threshold, but LABELLING
does. With the cut-offs uncalibrated, rank() still returns a correct order and
refuses to call anything a strong match. A confidence word with nothing behind
it is the fabrication the integrity rule forbids, and it is exactly what would
happen if NEVO's 0.88 / 0.72 were inherited as though they had been measured.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

# Said in words on screen, so a reader is never left to guess what a band means.
BAND_STRONG = "strong match"
BAND_POSSIBLE = "possible match"
BAND_WEAK = "weak match"
BAND_UNCALIBRATED = "not calibrated yet"

# How specific a match is depends on what the source published. An institution
# that lists departments can be matched precisely; one that publishes only
# schools cannot, and the reason sentence has to admit it. An honest reason beats
# a confident one — this is decision support for a human, not just a ranking.
LEVEL_NOTE = {
    "department": "department level",
    "programme": "programme level",
    "centre": "centre level",
    "centre of excellence": "centre level",
    "institute": "institute level, which is broader than a department, so this match is less specific",
    "cell": "office level, which describes a function rather than a teaching discipline",
    "school": "school level, which is broader than a department, so this match is less specific",
    # THE SECOND CONSUMER (services/gaps.py). There is no granularity concept
    # for a partner or a proposal the way there is for an institution row — but
    # test_an_unmapped_level_never_reads_as_more_precise requires every level to
    # produce a real note, so these are that same escape hatch, not a special
    # case: two entries rather than touching reason_for()'s empty-level path.
    "partner_profile": "a partner's declared capabilities",
    "proposal_gaps": "a proposal's declared gaps",
}


@dataclass(frozen=True)
class Candidate:
    """One searchable row. Deliberately domain-free.

    group_id is what is being RANKED; id is what MATCHED. An institution
    publishes many capability rows and is ranked once, on its best one. A partner
    has a single profile, so group_id and id coincide — which is why grouping
    lives here rather than in the caller: the second consumer already exists.
    """

    id: int
    group_id: int
    label: str
    level: str
    detail: str
    embedding: Sequence[float] | None


@dataclass(frozen=True)
class Match:
    group_id: int
    matched_id: int
    matched_label: str
    matched_level: str
    score: float
    band: str
    reason: str
    rank: int


def has_vector(embedding: Sequence[float] | None) -> bool:
    """Is there a vector here worth comparing?

    ONE PLACE, because the obvious spelling of this test is a live bug.
    `if not embedding` reads fine and works in a test that passes a list — but
    pgvector hands back a NUMPY ARRAY, and `not array` raises
    "The truth value of an array with more than one element is ambiguous".
    So the check passes every unit test and then breaks on the first row read
    out of the database.

    Found by running slice 1 against Neon. scripts/calibrate.py had been
    writing `list(c.embedding)` at every call site, which hid it — and left a
    trap for routing.py and gaps.py, which are not written yet.

    An all-zero vector is treated as absent too: it was never meaningfully
    compared, so it is skipped rather than scored 0.0, which would be a claim
    that it WAS compared and found unrelated.
    """
    if embedding is None:
        return False
    if len(embedding) == 0:
        return False
    return any(embedding)


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """1.0 identical, 0.0 unrelated, -1.0 opposite.

    pgvector's `<=>` returns cosine DISTANCE, and similarity is 1 - distance.
    This returns similarity directly, so nothing downstream has to remember
    which way round it is.
    """
    if len(a) != len(b):
        raise ValueError(
            f"Cannot compare a {len(a)}-dimensional vector with a {len(b)}-dimensional one."
        )
    dot = norm_a = norm_b = 0.0
    for x, y in zip(a, b):
        dot += x * y
        norm_a += x * x
        norm_b += y * y
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


def band_for(score: float, high: float | None, medium: float | None) -> str:
    """A word for the score, or an admission that we cannot give one yet.

    Returns BAND_UNCALIBRATED whenever a cut-off has not been measured. Build
    step 8 measures them against our own seeded rows; until then the screen says
    so rather than borrowing a number calibrated on someone else's data.
    """
    if high is None or medium is None:
        return BAND_UNCALIBRATED
    if high < medium:
        raise ValueError(
            f"Match cut-offs are inverted: high={high} is below medium={medium}. "
            "Every score would be labelled a strong match and BAND_POSSIBLE would "
            "be unreachable. Check config.py after calibration."
        )
    if score >= high:
        return BAND_STRONG
    if score >= medium:
        return BAND_POSSIBLE
    return BAND_WEAK


def reason_for(candidate: Candidate) -> str:
    """The sentence a person reads instead of trusting the number.

    It names WHAT matched and AT WHAT LEVEL, because "Civil Engineering —
    Geotechnical, Geomatics" and "School of Engineering" deserve different
    weight from the admin deciding whether to enter a team.
    """
    head = candidate.label.strip()
    if candidate.detail and candidate.detail.strip():
        head = f"{head} — {candidate.detail.strip()}"
    # NEVER fall back to no note. An unmapped level would then read as MORE
    # precise than a department match, which does say "matched at department
    # level" — inverting the exact signal this sentence exists to carry. The
    # CSV holds seven unit_type values and a new one can appear any time a
    # college is added, so the generic form is the safe floor.
    level = (candidate.level or "").strip()
    note = LEVEL_NOTE.get(level) or (f"{level} level" if level else "an unstated level")
    return f"{head} (matched at {note})"


def rank(
    query_embedding: Sequence[float],
    candidates: Iterable[Candidate],
    *,
    high: float | None = None,
    medium: float | None = None,
    limit: int | None = None,
) -> list[Match]:
    """Rank candidates against one query, best first, one Match per group.

    `high` and `medium` are the calibrated cut-offs. Passing None is legitimate
    and is the current state of this project: every Match then carries
    BAND_UNCALIBRATED, and the caller must render that rather than hide it.

    A candidate with no embedding is skipped, not scored as zero. Zero would be
    a claim that it was compared and found unrelated; it was never compared.
    """
    # THE QUERY SIDE IS GUARDED TOO, and its absence was the more dangerous gap.
    # A missing candidate is skipped below; a missing QUERY used to produce a
    # full ranked list. An all-zero vector of the right width makes every cosine
    # 0.0, and rank() would then emit every institution in group_id order, each
    # carrying a band word and a confident reason sentence, from a vector that
    # was never meaningfully compared. That is the "confident number with
    # nothing behind it" this module's docstring exists to prevent — and
    # routing.py and gaps.py, which are not written yet, would both have walked
    # into it. classification.classify() already guards its query; this did not.
    if not has_vector(query_embedding):
        return []

    best: dict[int, tuple[float, Candidate]] = {}

    for candidate in candidates:
        # An all-zero vector was never meaningfully compared either, so it is
        # skipped like a missing one rather than scored 0.0 — which would be a
        # claim that it was compared and found unrelated.
        if not has_vector(candidate.embedding):
            continue
        score = cosine_similarity(query_embedding, candidate.embedding)
        current = best.get(candidate.group_id)
        # The id tiebreak matters: a SQLAlchemy query without ORDER BY gives no
        # guaranteed row order, so without it the same institution could show
        # "Mechanical" on one page load and "Civil Engineering" on the next,
        # at the same rank and the same score.
        if current is None or (score, -candidate.id) > (current[0], -current[1].id):
            best[candidate.group_id] = (score, candidate)

    # Sort by score, then by group_id so equal scores order the same way every
    # run. Without the tiebreak the board could reorder between page loads with
    # nothing having changed, which reads as the engine being unstable.
    ordered = sorted(best.items(), key=lambda kv: (-kv[1][0], kv[0]))

    # `limit` IS FOR DISPLAY ONLY. It must never decide who can SEE a challenge.
    #
    # The reason is measured, not cautionary. Cohere does not return identical
    # embeddings for identical text across separate calls: four capability rows
    # with byte-identical text scored 0.2007 / 0.2006 / 0.2006 / 0.2006, purely
    # because one was embedded in a later batch (max element difference
    # 1.47e-03). So an exact tie cannot be detected, and any cut-off that tries
    # to will sometimes split institutions with genuinely equal claims on an
    # accident of batching.
    #
    # That is why the first-refusal window was dropped (decision 46). Every
    # college sees every open challenge; ranking only changes the ORDER in each
    # college's own queue, where a 0.0001 difference costs nobody anything.
    if limit is not None:
        ordered = ordered[:limit]

    return [
        Match(
            group_id=group_id,
            matched_id=candidate.id,
            matched_label=candidate.label,
            matched_level=candidate.level,
            score=score,
            band=band_for(score, high, medium),
            reason=reason_for(candidate),
            rank=position,
        )
        for position, (group_id, (score, candidate)) in enumerate(ordered, start=1)
    ]

