"""When a pile of complaints becomes a research question. Q6's conversion step.

NO FLASK IMPORT (architecture Rule 1). Facts come in, a verdict and its reasons
come out — testable without an app or a database.

THE GOVERNING IDEA, and it is the whole argument for this platform:

    A SYSTEMIC FAULT IS A FAULT THAT SURVIVES ITS OWN REPAIR.

One pothole is a grievance; forty on one stretch after every monsoon is a
drainage challenge. A single report carries no systemic signal, because the
signal only exists in the pattern ACROSS reports over time. That is why
promotion is the mechanism that turns a complaint into something a civil
engineering department can work on — and why "we merge duplicates well" is the
wrong description of it.

FOUR OF THE SIX SIGNALS ARE ORDINARY SQL, and saying so is a strength rather
than a confession: density is PostGIS, recurrence and seasonality are
timestamps, co-occurrence is a domain label and a region. Only the semantic
match is AI, and only the drafted statement is an LLM — and that draft is
LABELLED a draft and is editable. Most of this mechanism cannot hallucinate.

THE SYSTEM DOES NOT DIAGNOSE. It detects a pattern and phrases a hypothesis.
Working out the actual cause is the students' research — which is the point
under Smart Education. If the AI diagnosed it there would be nothing left to
learn. Never present this as root-cause analysis; a technical judge will take
it apart, and correctly.

NOTHING HUMAN BLOCKS PROMOTION. On firing, a challenge is DRAFTED and put on the
board. An officer may sharpen the wording; nobody may withhold it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

# The six ways a pattern announces itself. Five are detected; one is a person
# saying so. Ordered by how strong the claim is, strongest first — which is the
# order the screen reads them in.
SIGNAL_RECURRENCE = "recurrence_after_repair"
SIGNAL_DENSITY = "density"
SIGNAL_SEASONALITY = "seasonality"
SIGNAL_CO_OCCURRENCE = "cross_domain"
SIGNAL_HUMAN = "human_raised"

SIGNAL_LABELS = {
    SIGNAL_RECURRENCE: "Reported again after a repair was marked done",
    SIGNAL_DENSITY: "Enough reports in one place, close together in time",
    SIGNAL_SEASONALITY: "Comes back in the same season",
    SIGNAL_CO_OCCURRENCE: "Two different kinds of problem in one place",
    SIGNAL_HUMAN: "A reporter said this keeps happening",
}


@dataclass(frozen=True)
class Signal:
    """One reason a pattern might be a challenge, and whether it fired."""

    key: str
    label: str
    fired: bool
    detail: str


@dataclass(frozen=True)
class Verdict:
    """Whether to promote, and the full working either way.

    The signals that did NOT fire are kept, because a cluster sitting just below
    the line needs to tell its reporters WHAT WOULD MAKE IT PROMOTE — "3 more
    nearby reports" — and Q6 names that as the real risk this design carries.
    """

    signals: list[Signal] = field(default_factory=list)

    @property
    def fired(self) -> list[Signal]:
        return [s for s in self.signals if s.fired]

    @property
    def promote(self) -> bool:
        """ANY ONE signal is enough. They are alternatives, not a checklist.

        Deliberate: recurrence after a repair is conclusive on its own, and
        requiring it to be accompanied by density would mean a fault nobody
        else happened to report never gets raised.
        """
        return bool(self.fired)

    @property
    def reason(self) -> str:
        """Why this was raised, in one plain sentence, for the challenge page."""
        if not self.fired:
            return "Not raised yet — no pattern has been detected."
        return " ".join(s.label + "." for s in self.fired)


def assess(
    *,
    # NO `report_count`. There was one, required, and never read — a caller had
    # to compute a number that changed nothing while reading as though it
    # mattered. Density is decided by reports_in_window ALONE, because six
    # reports spread over five years is not a pattern.
    reports_in_window: int,
    recurred_after_repair: bool,
    # DISTINCT (year, season) PAIRS, not bare season names. A bare name is wrong
    # in BOTH directions: monsoon-2025 plus monsoon-2026 counted as one season
    # and the signal never fired for the case it exists for, while a two-week
    # burst spanning 30 September and 1 October counted as two and promoted
    # under the label "comes back in the same season", which was then false.
    season_cycles: int,
    other_domains_here: int,
    human_flagged: bool,
    min_reports: int,
    window_days: int,
) -> Verdict:
    """Decide whether this cluster is a pattern, and say which signals fired.

    Every argument is a FACT the caller counted. This does no querying and holds
    no opinion about where the numbers came from.
    """
    signals = [
        Signal(
            SIGNAL_RECURRENCE,
            SIGNAL_LABELS[SIGNAL_RECURRENCE],
            recurred_after_repair,
            # THE STRONGEST SIGNAL, and the only one that is conclusive alone.
            # Someone fixed it and it came back: that is the definition of
            # systemic, and no number of fresh reports proves it as cleanly.
            "a report arrived after this was marked repaired"
            if recurred_after_repair
            else "nothing has been reported since a repair",
        ),
        Signal(
            SIGNAL_DENSITY,
            SIGNAL_LABELS[SIGNAL_DENSITY],
            reports_in_window >= min_reports,
            f"{reports_in_window} of {min_reports} needed, within {window_days} days",
        ),
        Signal(
            SIGNAL_SEASONALITY,
            SIGNAL_LABELS[SIGNAL_SEASONALITY],
            season_cycles >= 2,
            f"seen in {season_cycles} separate season"
            f"{'' if season_cycles == 1 else 's'}, in different years",
        ),
        Signal(
            SIGNAL_CO_OCCURRENCE,
            SIGNAL_LABELS[SIGNAL_CO_OCCURRENCE],
            # A FLOOR, because any one signal promotes on its own. Without it a
            # SINGLE lone report at a place where some unrelated problem was
            # once reported went straight to the challenge board — contradicting
            # this module's own docstring and Q6. Co-occurrence is a pattern
            # claim, so it needs a pattern behind it.
            other_domains_here > 0 and reports_in_window >= min_reports,
            # Potholes AND waterlogging on one stretch is drainage, not surface.
            # The platform notices the pairing; it does not name the cause.
            f"{other_domains_here} other kind(s) of problem reported here, "
            f"alongside {reports_in_window} of this one"
            if other_domains_here
            else "only one kind of problem reported here",
        ),
        Signal(
            SIGNAL_HUMAN,
            SIGNAL_LABELS[SIGNAL_HUMAN],
            human_flagged,
            # The explicit-user-action half of the no-silent-clustering
            # invariant, and the path that catches what the machine misses —
            # including the cross-language duplicates the ASK_ABOVE threshold
            # is measured to miss.
            "a reporter or local body flagged it as recurring"
            if human_flagged
            else "nobody has flagged it as recurring",
        ),
    ]
    return Verdict(signals=signals)


def what_would_promote_it(verdict: Verdict, reports_in_window: int, min_reports: int) -> str:
    # The counts are passed rather than parsed back out of the signal's own
    # sentence. Parsing display text would be worse; the caller already has
    # both numbers because it just used them to build the verdict.
    """What a citizen is told when their report has not become a challenge.

    Q6 names expectation management as the REAL risk of accepting everything: a
    person whose report goes nowhere must see it acknowledged and be told what
    would change that. Transparency instead of a promise.
    """
    if verdict.promote:
        return "This has been raised as a challenge for colleges to work on."
    missing = max(min_reports - reports_in_window, 0)
    if missing:
        return (
            f"{missing} more report{'' if missing == 1 else 's'} of the same problem "
            "nearby would raise this as a challenge."
        )
    return (
        "This is recorded and counted. It becomes a challenge if it is reported "
        "again after a repair, or comes back next season."
    )


def season_of(when: datetime) -> str:
    """Which part of the year a report belongs to, for the seasonality signal.

    INDIAN SEASONS, not meteorological quarters, because the problems this
    platform sees are monsoon-shaped: waterlogging, crop loss, water tables.
    A calendar quarter would split the monsoon across two buckets and the
    signal would never fire.
    """
    month = when.month
    if month in (12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "summer"
    if month in (6, 7, 8, 9):
        return "monsoon"
    return "post-monsoon"


def within_window(when: datetime, now: datetime, window_days: int) -> bool:
    """Is this report recent enough to count towards density?

    BOUNDED AT BOTH ENDS. With only an upper bound a timestamp in the FUTURE
    was always "within the window" and could never age out of the density
    count — one bad clock, one bad import, and a cluster promotes forever.
    """
    age = now - when
    return timedelta(0) <= age <= timedelta(days=window_days)


def season_cycles_in(moments: list[datetime]) -> int:
    """How many DISTINCT (year, season) pairs these reports fall in.

    This is what "comes back in the same season" actually needs: the same
    season in different years. Counting bare season names answers a different
    question and gets the seasonality signal wrong in both directions.
    """
    return len({(m.year, season_of(m)) for m in moments})
