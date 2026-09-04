"""Which of the PS's ten domains is this about? (PS component 2.)

NO FLASK IMPORT (architecture Rule 1). Candidate rows and a query vector come in,
a decision comes out — so this is testable and calibratable without an app.

DO NOT CONFUSE THIS WITH THE SPAM CLASSIFIER. Decision 25 draws the line and it
matters, because they sound alike and only one of them was sidelined:

  · the SPAM classifier is a FILTER. Sidelined — no scikit-learn, no model file,
    no training. It renders as "not evaluated for this domain" and stays a seam.
  · the DOMAIN classifier is CATEGORISATION. Explicitly required by PS component
    2, and it is this file. It runs on the Cohere embeddings that dedup and
    routing already compute, so it needs no ML dependency at all.

WHY IT REUSES matching.py RATHER THAN REIMPLEMENTING COSINE. Rung 2: the
comparison is identical — one query vector against many document vectors, best
first. What differs is only what a caller does with the answer. Reusing it also
means the tie behaviour, the skip-a-missing-embedding rule and the id tiebreak
are fixed in one place rather than drifting between two.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from .matching import Candidate, cosine_similarity, has_vector

# How far ahead the top domain must be before we call it decided.
#
# THIS IS NOT A CALIBRATED CUT-OFF AND MUST NOT BE READ AS ONE. The match
# thresholds in config.py were measured against seeded rows by scripts/
# calibrate.py; this is a MARGIN between two scores in the same comparison, which
# is a different quantity. It is deliberately small: the honest claim is only
# "these two are too close to separate", and a large margin would start refusing
# to classify reports that are perfectly clear.
#
# A report that lands inside it is not given a domain at all — see classify().
AMBIGUOUS_MARGIN = 0.01


@dataclass(frozen=True)
class Classification:
    """What the classifier decided, and what it looked at to decide.

    `domain_id` is None when the top two domains are within AMBIGUOUS_MARGIN.
    That is a real answer, not a failure: a report about a school building with
    cracks is genuinely both education and urban development, and the honest
    move is to say so rather than to pick one on the fourth decimal place.

    Every field a screen might show is here, because "show the reason, not just
    the result" applies to this number exactly as it applies to routing.
    """

    domain_id: int | None
    domain_name: str | None
    score: float | None
    runner_up_name: str | None
    runner_up_score: float | None
    reason: str

    @property
    def is_decided(self) -> bool:
        return self.domain_id is not None


def classify(
    report_embedding: Sequence[float] | None,
    domains: Iterable[Candidate],
) -> Classification:
    """Pick the closest domain, or admit that two are too close to separate.

    `domains` are Candidates built from the domains table — id, name and the
    embedded description. The report is the QUERY side and the domain is the
    DOCUMENT side; embeddings.embed_query / embed_document keep that straight,
    and flipping it produces numbers that still look exactly like scores.
    """
    if not has_vector(report_embedding):
        # Never guess a domain from nothing. A wrong domain is not a cosmetic
        # error: it is what the dashboard's domain split counts, and it decides
        # which reports are compared for duplicates and density.
        return Classification(
            None, None, None, None, None,
            "Not classified — this report has not been analysed yet.",
        )

    scored = []
    for domain in domains:
        # Skipped, not scored zero. Zero would claim it was compared and found
        # unrelated; it was never compared.
        if not has_vector(domain.embedding):
            continue
        scored.append((cosine_similarity(report_embedding, domain.embedding), domain))

    if not scored:
        return Classification(
            None, None, None, None, None,
            "Not classified — no topic descriptions have been analysed yet.",
        )

    # -score then id: without the id tiebreak two identically-scoring domains
    # could swap places between page loads with nothing having changed.
    scored.sort(key=lambda pair: (-pair[0], pair[1].id))
    top_score, top = scored[0]
    second_score, second = scored[1] if len(scored) > 1 else (None, None)

    if second_score is not None and (top_score - second_score) < AMBIGUOUS_MARGIN:
        return Classification(
            None, None, top_score, second.label, second_score,
            f"Too close to call between {top.label} and {second.label}. "
            "A person should choose.",
        )

    return Classification(
        top.id, top.label, top_score,
        second.label if second is not None else None,
        second_score,
        f"Closest to {top.label}"
        + (f", ahead of {second.label}." if second is not None else "."),
    )
