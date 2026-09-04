"""A promoted cluster, the institutions it was matched to, and who took it up.

DECISION 46 (2026-09-02) REPLACED THE FIRST-REFUSAL WINDOW WITH PLAIN RANKING.
A promoted challenge is visible to EVERY institution immediately. Routing only
changes the ORDER in each college's own queue — screen 5's "Suggested for you"
tab — and never hides anything from anyone.

    open      -> every institution can see it and accept. The normal state.
    unclaimed -> nobody has accepted after the configured period; surfaced on
                 the government dashboard, where an officer may invite directly.

Why the window went: routing is a deliberately weak signal (decision 42) that
answers "does this college teach a fitting discipline?", never "which college is
better" — so using it to HIDE a challenge for three days was a weak signal doing
a strong job. And it could not be done fairly: Cohere returns slightly different
vectors for identical text across calls, so an exact tie is undetectable and any
cut-off eventually splits equal claims on an accident of batching.

This restores decision 5 in its original form — "routing recommends; it does not
allocate" — and the PS's "institutional assignment" language is satisfied by the
ranked "Suggested for you" tab, which is where decision 5 always put it.
"""

from __future__ import annotations

from pgvector.sqlalchemy import Vector

from ..constants import EMBED_DIMENSION
from ..extensions import db
from .shared import now

VISIBILITY_STATES = ("open", "unclaimed")

# Acceptance is non-exclusive: several institutions may each field a team.
# "Accepted" means "we are entering a team", not "we own this".
ACCEPTANCE_STATES = ("proposed", "accepted", "assigned", "declined")


class Challenge(db.Model):
    __tablename__ = "challenges"

    id = db.Column(db.Integer, primary_key=True)
    cluster_id = db.Column(db.Integer, db.ForeignKey("clusters.id"), index=True)
    domain_id = db.Column(db.Integer, db.ForeignKey("domains.id"), index=True)
    region_id = db.Column(db.Integer, db.ForeignKey("regions.id"), index=True)

    statement = db.Column(db.Text, nullable=False)

    # The statement is LLM-drafted on promotion and labelled draft on screen.
    # Nothing human blocks it reaching the board (invariant) — an officer may
    # sharpen the wording, and the university sharpens it again on accept.
    # Framing the research question is legitimately part of the research.
    is_draft = db.Column(db.Boolean, nullable=False, default=True)

    # Defaulting to "open" is safe now, and was not before. Under the old window
    # a challenge could sit in "routed" with a NULL expiry — invisible to every
    # institution and never picked up by the sweep, because NULL < now() is not
    # true. With no window there is no invisible state to fall into: a promoted
    # challenge is open to everyone the moment it exists.
    visibility_state = db.Column(
        db.String(32), nullable=False, default="open", index=True
    )

    # input_type="search_query" — the challenge is the thing being matched.
    embedding = db.Column(Vector(EMBED_DIMENSION))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    acceptances = db.relationship("ChallengeAcceptance", backref="challenge", lazy="select")

    # A RoutingMatch table lived here through step 3 — one institution's rank
    # against one challenge, meant to persist the reason sentence. DROPPED
    # 2026-09-03, caught by /code-review on slice 8: zero writes anywhere in
    # app/, seed/ or scripts/ — routing is computed LIVE, every request, by
    # services/routing.rank_institutions() reading challenge.embedding and
    # institution_capabilities.embedding directly (matching decision 2's
    # "derived, never stored" pattern everywhere else in this schema). No
    # decision names a scheduled future reader, unlike the reversed findings
    # in this file's history (INPUT_TYPE_QUERY/DOCUMENT) — this was dead
    # scaffolding, not an early second consumer. Migration `<see next revision>`.


class ChallengeAcceptance(db.Model):
    """One institution taking up one challenge. Non-exclusive (decision 6).

    One approval, held by the university admin (Innovation Cell / IIC / R&D
    office): accept, then assign a department, then a faculty mentor.
    """

    __tablename__ = "challenge_acceptances"

    id = db.Column(db.Integer, primary_key=True)
    challenge_id = db.Column(
        db.Integer, db.ForeignKey("challenges.id"), nullable=False, index=True
    )
    institution_id = db.Column(
        db.Integer, db.ForeignKey("institutions.id"), nullable=False, index=True
    )
    state = db.Column(db.String(32), nullable=False, default="proposed")  # ACCEPTANCE_STATES

    accepted_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    department_capability_id = db.Column(
        db.Integer, db.ForeignKey("institution_capabilities.id")
    )
    faculty_mentor_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    # A human decision's reason is human-authored (invariant). drafting.py is
    # never called on this field. AI may simplify recorded reasoning for display;
    # it must never originate it.
    declined_reason = db.Column(db.Text)

    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    __table_args__ = (
        db.UniqueConstraint("challenge_id", "institution_id", name="uq_acceptance_pair"),
    )
