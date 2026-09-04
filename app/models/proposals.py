"""What a college proposes, who is on the team, and how industry attaches.

Q3 — proposals are NEVER ranked. There is no honest mechanism for "how well does
this solve the problem": text similarity to the challenge would reward the
proposal that restates the brief in the same words, and there is no ground truth,
because nobody knows which solution works until it is built. That is the entire
reason a pilot exists. So there is no score column here and there never will be.

Proposals are shown side by side in SUBMISSION ORDER, labelled as such on screen,
with a factual strip. The platform assembles; the human judges.
"""

from __future__ import annotations

from pgvector.sqlalchemy import Vector

from ..constants import EMBED_DIMENSION
from ..extensions import db
from .shared import now

# A mentor is not a role. It is a relationship on a project.
MENTOR_KINDS = ("faculty", "industry")

# Industry runs both ways (decision 7), but nothing binds until the university
# accepts — the institution mediates even when industry moved first.
OFFER_DIRECTIONS = ("university_requested", "partner_offered")
OFFER_STATES = ("open", "accepted", "declined", "withdrawn")


class Proposal(db.Model):
    __tablename__ = "proposals"

    id = db.Column(db.Integer, primary_key=True)
    challenge_id = db.Column(
        db.Integer, db.ForeignKey("challenges.id"), nullable=False, index=True
    )
    institution_id = db.Column(
        db.Integer, db.ForeignKey("institutions.id"), nullable=False, index=True
    )
    title = db.Column(db.String(300), nullable=False)
    body = db.Column(db.Text, nullable=False)

    # ONE FIELD, TWO CONSUMERS, and this is deliberate:
    #   1. the industry matching engine ranks partners against what this says
    #      is missing — hardware, field testing, funding (decision 8);
    #   2. it is also the Learning Ledger's first reflection prompt, "what do
    #      you not know yet?" (decision 21).
    # A good-but-incomplete proposal is a well-specified matching input, not a
    # reject.
    declared_gaps = db.Column(db.Text)

    # A DEPARTURE FROM ARCHITECTURE §7, flagged on the same terms as the
    # `startups` table and domains.description/.embedding (decisions 36, 49).
    # §7 gives Proposal no embedding column, but the engine's second consumer
    # (services/gaps.py) needs one: without a stored vector, ranking partners
    # for a proposal — or proposals for a partner, screen 12 — would mean
    # calling Cohere on every page view instead of once, at write time, the way
    # challenges.embedding already works. input_type="search_query", same
    # direction as Challenge — declared_gaps is "the thing being matched"
    # (decision 52). Embedded in university/routes.py's proposal() route,
    # best-effort like every other embed call: a Cohere outage must not stop
    # the proposal from saving.
    embedding = db.Column(Vector(EMBED_DIMENSION))

    submitted_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    # No score, no rank, no "strength" column. See the module docstring.

    # One institution, one proposal per challenge, "edited in place" (screen 7).
    # Without this a double-click or a retried POST can insert two rows for the
    # same institution: screen 6's two-up comparison then shows the same
    # college twice, and _proposal_for().first() becomes non-deterministic
    # about which one team formation (screen 8) attaches to.
    __table_args__ = (
        db.UniqueConstraint("challenge_id", "institution_id", name="uq_proposal_per_institution"),
    )


class Team(db.Model):
    """Multidisciplinary by requirement — across two or more departments."""

    __tablename__ = "teams"

    id = db.Column(db.Integer, primary_key=True)
    proposal_id = db.Column(
        db.Integer, db.ForeignKey("proposals.id"), nullable=False, unique=True
    )

    members = db.relationship("TeamMember", backref="team", lazy="select")


class TeamMember(db.Model):
    """A student on a team, with the discipline they bring.

    capability_id is what lets a proposal be described to an industry partner BY
    DISCIPLINE AND NEVER BY NAME: "three students — civil, electronics, data
    science — with a faculty mentor in water resources". That phrasing is the
    industry invariant made renderable.
    """

    __tablename__ = "team_members"

    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey("teams.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    capability_id = db.Column(db.Integer, db.ForeignKey("institution_capabilities.id"))

    __table_args__ = (db.UniqueConstraint("team_id", "user_id", name="uq_team_member"),)


class ProjectMentor(db.Model):
    """Two mentors, one relationship type.

    The FACULTY mentor owns the team, the learning outcome and the institutional
    accountability, and always exists. The INDUSTRY mentor is optional, advises
    on a declared gap, is granted through the university's workflow, and never
    sees the team by name.
    """

    __tablename__ = "project_mentors"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id"), nullable=False, index=True
    )
    mentor_kind = db.Column(db.String(32), nullable=False)  # MENTOR_KINDS
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))  # faculty
    partner_id = db.Column(db.Integer, db.ForeignKey("partners.id"))  # industry

    __table_args__ = (
        db.UniqueConstraint(
            "project_id", "mentor_kind", "user_id", "partner_id",
            name="uq_project_mentor",
            postgresql_nulls_not_distinct=True,
        ),
    )

    # TWO RULES THIS TABLE CANNOT ENFORCE, and they live in services/ on purpose:
    #   1. exactly one of user_id / partner_id is set (never both, never neither);
    #   2. exactly one faculty mentor per project — the docstring says the faculty
    #      mentor "always exists", and the Learning Ledger reads this table, so a
    #      duplicate or empty row surfaces as a WRONG LEDGER rather than an error.
    # Both are policy, and Rule 3 keeps policy in Python: a CHECK constraint or a
    # partial index would hide the rule from the service that owns it. The unique
    # constraint above is shape (no exact duplicate rows) and is allowed.


class Offer(db.Model):
    """A partner backing something, or a university asking a partner for backing.

    Attaches to a PROJECT or a PROPOSAL — never to a student (invariant). Every
    industry relationship is mediated by the institution.

    Industry backing is displayed prominently on the comparison strip and NEVER
    sorts anything. Showing and sorting are different acts: one informs a human,
    the other quietly decides for them — and a partner's money must not decide a
    pilot.
    """

    __tablename__ = "offers"

    id = db.Column(db.Integer, primary_key=True)
    subject_type = db.Column(db.String(40), nullable=False)  # proposal | project
    subject_id = db.Column(db.Integer, nullable=False)
    partner_id = db.Column(db.Integer, db.ForeignKey("partners.id"), nullable=False, index=True)
    direction = db.Column(db.String(40), nullable=False)  # OFFER_DIRECTIONS
    what_offered = db.Column(db.Text, nullable=False)  # human-authored
    state = db.Column(db.String(32), nullable=False, default="open")  # OFFER_STATES
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    __table_args__ = (
        db.Index("ix_offers_subject", "subject_type", "subject_id"),
        # A double-click on "Offer to help" must not create two live offers on
        # one proposal — but a partner who withdrew must be free to offer
        # again, so this is PARTIAL: only one OPEN offer per partner/subject at
        # a time, not one ever. A full unique constraint (Proposal's pattern)
        # would be the wrong shape here for exactly that reason.
        db.Index(
            "uq_offer_open_once", "partner_id", "subject_type", "subject_id",
            unique=True, postgresql_where=db.text("state = 'open'"),
        ),
    )
