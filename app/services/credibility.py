"""How trustworthy a report or a cluster looks, and WHY. Six inputs.

NO FLASK IMPORT (architecture Rule 1). Counts and attestations come in, a score
and its working come out — so this is testable without an app or a database.

THE SCORE IS DERIVED AND HAS NOWHERE TO BE STORED. There is no credibility
column anywhere in the schema, by design (invariant: "credibility is derived,
never stored"). A new trust source is a new input here, not a migration.

FOUR OF THE SIX ARE COUNTED FROM ROWS, NOT READ FROM AN ATTESTATION VALUE.
Set by the user 2026-09-03: "count them for real." The seeder writes a flat
value=1.0 on cluster_size, evidence and community; those values are IGNORED.
A hand-written mark standing in for a count is the seeded computation the
integrity rule forbids — it would not move if you deleted five of the six
reports, and a judge asking "what happens if I remove one?" would see nothing
change.

  cluster_size        COUNTED  reports in the cluster
  submitter_channel   DERIVED  from the reporter's organisation_type
  evidence            COUNTED  photos, videos and documents attached
  community           COUNTED  confirmations from other reporters
  officer             ATTESTED a person ticked it, or nobody has
  ai_content_check    ABSENT   always "not evaluated for this domain" (decision 25)

"NOT EVALUATED" IS LEFT OUT OF THE AVERAGE, NEVER COUNTED AS ZERO. The divisor
is the weight of the inputs that actually have an answer. Counting a missing
check as zero would punish a report for something nobody ran — the fabrication
in reverse — and it is what makes the officer's tick behave as decision 2
requires: adding it can only ever RAISE the score, and it never gates anything.

THE SCORE SORTS; IT DOES NOT GATE (decision 3). Nothing here refuses a report,
hides one, or keeps a challenge off the board. Every report is accepted (Q6).
"""

from __future__ import annotations

from dataclasses import dataclass

# The six, in the order a person reads them: the ones about the problem first,
# then the ones about who vouched for it.
INPUT_ORDER = (
    "cluster_size",
    "submitter_channel",
    "evidence",
    "community",
    "officer",
    "ai_content_check",
)

# What each input is called on screen. Plain language, never system language:
# "Reports about this problem", not "cluster_size".
INPUT_LABELS = {
    "cluster_size": "Reports about this problem",
    "submitter_channel": "Who reported it",
    "evidence": "Photos and documents",
    "community": "Others who confirmed it",
    "officer": "Officer inspected it",
    "ai_content_check": "AI content check",
}

# The sentence shown where an input has no answer. Said in words, in the place
# the number would have been — this IS the integrity stance, made visible.
NOT_EVALUATED = "not evaluated for this domain"
NOT_YET = "not yet"


@dataclass(frozen=True)
class Input:
    """One of the six, with the raw fact that produced it.

    `value` is None when there is no answer, and that is a first-class state,
    not a missing one. `detail` is the countable fact behind the figure — "6
    reports", "3 photos" — so the screen can show the working rather than a
    number the reader must trust.
    """

    key: str
    label: str
    value: float | None
    detail: str
    weight: float

    @property
    def evaluated(self) -> bool:
        return self.value is not None


@dataclass(frozen=True)
class Credibility:
    """The score and everything needed to justify it on screen."""

    score: float
    inputs: list[Input]

    @property
    def counted(self) -> list[Input]:
        return [i for i in self.inputs if i.evaluated]

    @property
    def skipped(self) -> list[Input]:
        return [i for i in self.inputs if not i.evaluated]


def _capped(count: int, full_mark: int) -> float:
    """A count as a 0–1 figure. More than enough is not more than full marks."""
    if full_mark <= 0:
        return 0.0
    return min(count / full_mark, 1.0)


def assess(
    *,
    report_count: int,
    organisation_type: str | None,
    evidence_count: int,
    confirmation_count: int,
    officer_attested: bool,
    weights: dict[str, float],
    submitter_weights: dict[str, float],
    promotion_min_reports: int,
    evidence_for_full_mark: int,
    confirmations_for_full_mark: int,
) -> Credibility:
    """Work the six inputs out from real counts, and say what each one was.

    Every argument is a FACT the caller counted, never a stored score. The
    caller does the querying; this does the arithmetic and the explaining.
    """
    # LEAVING AN INPUT OUT IS NOT NEUTRAL, AND ASSUMING IT WAS WAS A REAL BUG.
    # A weighted mean only ignores a dropped input when that input's value
    # equals the current mean. `citizen` is 0.25 — far BELOW the mean — so
    # dropping it RAISED the score, and an unrecognised account type scored
    # 1.0000: tying a government department and beating every citizen and local
    # body. Measured, and the test passed the whole time because it asserted
    # only that the value was None.
    #
    # So an unknown type is not "not evaluated" — it is counted at the LOWEST
    # trust we know. A role nobody has weighted yet must never outrank one that
    # has been. Same reasoning as only()'s allow-list: forgetting denies rather
    # than permits, and failure lands on the safe side.
    #
    # This is why `officer` is safe to drop and this was not: officer is 1.0,
    # at or above any mean, so its absence can only lower the score — which is
    # exactly what decision 2 requires.
    channel = submitter_weights.get(organisation_type or "citizen")
    recognised = channel is not None
    if not recognised:
        channel = min(submitter_weights.values())

    inputs = [
        Input(
            "cluster_size",
            INPUT_LABELS["cluster_size"],
            # Tied to the promotion threshold rather than a number of its own:
            # "as many reports as this pattern needs" is what full marks means.
            _capped(report_count, promotion_min_reports),
            f"{report_count} of {promotion_min_reports} needed to raise a challenge",
            weights["cluster_size"],
        ),
        Input(
            "submitter_channel",
            INPUT_LABELS["submitter_channel"],
            channel,
            _channel_detail(organisation_type, recognised),
            weights["submitter_channel"],
        ),
        Input(
            "evidence",
            INPUT_LABELS["evidence"],
            _capped(evidence_count, evidence_for_full_mark),
            f"{evidence_count} attached",
            weights["evidence"],
        ),
        Input(
            "community",
            INPUT_LABELS["community"],
            _capped(confirmation_count, confirmations_for_full_mark),
            f"{confirmation_count} said it was the same problem",
            weights["community"],
        ),
        Input(
            "officer",
            INPUT_LABELS["officer"],
            # ABSENT, not zero, when nobody has looked. Zero would say an
            # officer inspected and found nothing, which is a different claim
            # and one nobody made. This is also what keeps decision 2 true:
            # the tick can only ever add weight.
            1.0 if officer_attested else None,
            "confirmed by a government officer" if officer_attested else NOT_YET,
            weights["officer"],
        ),
        Input(
            "ai_content_check",
            INPUT_LABELS["ai_content_check"],
            # ALWAYS None. Decision 25 sidelined the spam classifier: it was
            # trained on Delhi civic-infrastructure text and has never been
            # evaluated on education, health or agriculture reports. A
            # confident label from a distribution it has never seen is worse
            # than abstaining, and the seam stays so a trained one can drop in.
            None,
            NOT_EVALUATED,
            weights["ai_content_check"],
        ),
    ]

    # THE DIVISOR IS THE WEIGHT OF WHAT WAS ACTUALLY ANSWERED. An unevaluated
    # input drops out of both halves of the fraction, so it neither helps nor
    # harms — which is the only honest treatment of "nobody ran this check".
    answered = [i for i in inputs if i.evaluated]
    divisor = sum(i.weight for i in answered)
    score = (
        sum(i.value * i.weight for i in answered) / divisor if divisor > 0 else 0.0
    )
    return Credibility(score=score, inputs=inputs)


def _channel_detail(organisation_type: str | None, recognised: bool) -> str:
    """Who reported it, in words a citizen would use for themselves."""
    if not recognised:
        return "an account type we do not recognise, counted at the lowest trust"
    return {
        "citizen": "a citizen account",
        "pri": "a Panchayati Raj body",
        "ulb": "an urban local body",
        "department": "a government department",
    }.get(organisation_type or "citizen", "a citizen account")
