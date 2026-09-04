"""The near match shown to the NEW reporter, at submission, with its photo.

Refined 2026-09-01 and the direction matters: this asks the person who is
submitting right now, not the people who reported it before. They are already in
the session, they can see what they are being asked to match against, and nobody
gets notification spam.

  yes -> they join as a corroborator, and a report_links row records it
  no  -> a separate report, and that "no" is ITSELF data: two distinct things at
         one place. REPORT_LINK_KINDS carries "distinct" for exactly this.

Either way the invariant holds: no cluster is created silently. A link exists
only because a person answered a question about it.

NO FLASK IMPORT (Rule 1). The caller does the querying and passes rows in.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from .matching import cosine_similarity, has_vector


@dataclass(frozen=True)
class NearbyReport:
    """One existing report a new one might be a duplicate of."""

    id: int
    raw_text: str
    photo_path: str | None
    embedding: Sequence[float] | None
    # Metres between the two reports, or None when either has no exact point.
    # The exact spot is optional on screen 3, so None is the ORDINARY case and
    # must read as "no distance was measured", never as "zero metres away".
    metres_away: float | None = None


@dataclass(frozen=True)
class NearMatch:
    report: NearbyReport
    similarity: float
    reason: str


# How alike two reports must read before we interrupt someone to ask.
#
# MEASURED 2026-09-02 against the seeded rows in Neon, and the measurement does
# NOT fully support a threshold. Reproduce with scripts/calibrate.py.
#
#   the live sixth report, against the seeded five      0.6155
#   three different problems at the same place          0.3042 - 0.3452
#     (a dead handpump, a broken street light, an absent teacher)
#
# On that evidence 0.50 is comfortable: every unrelated control is far below it
# and the real duplicate is far above.
#
# THE PART THAT DOES NOT FLATTER IT, KEPT BECAUSE IT IS TRUE. The six seeded
# reports are all about the SAME wall, and their similarity to each other ranges
# from 0.3090 to 0.6848. The floor of that range sits BELOW the unrelated
# controls. The split is language: English-to-English pairs score 0.50-0.51 and
# Hinglish-to-Hinglish 0.68, while English-to-Hindi and English-to-Hinglish pairs
# fall to 0.31-0.44. The two groups OVERLAP, so no single number separates
# "same problem" from "different problem" across languages in this data.
#
# calibrate.py refuses to emit a routing cut-off when its groups overlap, and the
# same honesty applies here: this is NOT a calibrated boundary between duplicate
# and not. It is a threshold on WHEN TO ASK A PERSON, which is a weaker and
# achievable claim — the person, not the number, decides.
#
# CONSEQUENCE TO STATE OUT LOUD RATHER THAN DISCOVER ON STAGE: a Hindi report
# duplicating an English one will often NOT trigger the question. Reports are
# still accepted (Q6), still counted, still on the map — they simply are not
# offered the chance to be joined automatically, and the human-raised promotion
# path exists precisely for what the machine misses.
#
# Set where a wrong answer is cheapest in the direction that is left. Asking
# needlessly costs one click and stores a useful "distinct" row; asking too
# rarely means a pattern silently fails to form.
#
# THIS IS A FLOOR ON ASKING, NEVER ON ACCEPTING. Every report is accepted
# whatever this number says.
ASK_ABOVE = 0.50


def near_match(
    new_embedding: Sequence[float] | None,
    candidates: Iterable[NearbyReport],
) -> NearMatch | None:
    """The single closest existing report worth asking about, or None.

    ONE, not a list, and that is a deliberate interface decision. The question
    put to the reporter is "is this the same problem?" — which they can answer by
    looking at one photograph. A list of five turns a yes/no into a
    disambiguation task at the exact moment the person is trying to report a
    crack in a school, and the invariant only needs a confirmed link, not a
    ranked shortlist.
    """
    if not has_vector(new_embedding):
        return None

    best: NearMatch | None = None
    for candidate in candidates:
        if not has_vector(candidate.embedding):
            continue
        similarity = cosine_similarity(new_embedding, candidate.embedding)
        if similarity < ASK_ABOVE:
            continue
        # Strictly greater, plus the id order the caller supplies, so the same
        # submission asks about the same report every time.
        if best is None or similarity > best.similarity:
            best = NearMatch(candidate, similarity, _reason(candidate))
    return best


def _reason(candidate: NearbyReport) -> str:
    """The sentence, with a real distance only where one was actually measured.

    Rounded to the nearest 50m and never below "almost the same place". Reading
    "37 metres away" off a phone's GPS claims a precision consumer geolocation
    does not have — the accuracy radius is commonly tens of metres — and a
    citizen only needs to know whether it is the same wall.
    """
    metres = candidate.metres_away
    if metres is None:
        # NEVER CLAIM A DISTANCE THAT WAS NOT MEASURED. The exact spot is
        # optional on screen 3, so most pairs have none, and "200 metres away"
        # on a pair where nobody shared a location is a number with nothing
        # behind it.
        return "Someone has already reported something similar in the same place."
    if metres < 50:
        return "Someone reported something similar at almost the same spot."
    return (
        "Someone reported something similar about "
        f"{round(metres / 50) * 50:,.0f} metres away."
    )
