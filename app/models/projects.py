"""An accepted proposal, followed to the end — PS component 5.

Milestones, deliverables, approvals, documentation, testing outcomes, IP and
implementation status. All of it, and none of it invented.
"""

from __future__ import annotations

from ..extensions import db
from .shared import now

PROJECT_STATUSES = ("active", "completed", "abandoned")
MILESTONE_STATUSES = ("pending", "in_progress", "done", "missed")
DELIVERABLE_KINDS = ("document", "prototype", "dataset", "test_result", "presentation")

IP_KINDS = ("patent", "copyright", "design", "trademark", "trade_secret")
# We RECORD; we never adjudicate ownership.
IP_STATUSES = ("disclosed", "filed", "published", "granted")

# Outcomes are never auto-verified (invariant). A completed project with an
# unresolved outcome is CORRECT, not a bug.
OUTCOME_STATUSES = ("awaiting_data", "verified", "not_achieved")


class Project(db.Model):
    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    proposal_id = db.Column(
        db.Integer, db.ForeignKey("proposals.id"), nullable=False, unique=True
    )
    status = db.Column(db.String(32), nullable=False, default="active", index=True)

    # Selection happens ONCE, at deployment (decision 9), because you cannot
    # build three water systems in one village. The actor is the government
    # officer scoped to the owning district (decision 13 / 2026-09-01).
    #
    # This does not contradict "government does not choose the university":
    # government may not choose WHO WORKS on a problem — an upstream gate — but
    # does choose WHAT GETS DEPLOYED on its ground, downstream, after the work
    # exists.
    selected_for_pilot_at = db.Column(db.DateTime(timezone=True))
    selected_by = db.Column(db.Integer, db.ForeignKey("users.id"))

    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    milestones = db.relationship(
        "Milestone", backref="project", lazy="select", order_by="Milestone.seq"
    )


class Milestone(db.Model):
    """University-set, from an editable default template (decision 18).

    Government-set milestones would rebuild the bottleneck decision 1 removed.
    """

    __tablename__ = "milestones"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id"), nullable=False, index=True
    )
    seq = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(300), nullable=False)
    due_date = db.Column(db.Date)
    status = db.Column(db.String(32), nullable=False, default="pending")

    __table_args__ = (db.UniqueConstraint("project_id", "seq", name="uq_milestone_seq"),)


class Deliverable(db.Model):
    __tablename__ = "deliverables"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id"), nullable=False, index=True
    )
    milestone_id = db.Column(db.Integer, db.ForeignKey("milestones.id"))
    kind = db.Column(db.String(40), nullable=False)  # DELIVERABLE_KINDS
    title = db.Column(db.String(300), nullable=False)
    path = db.Column(db.String(500))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)


class IPDeclaration(db.Model):
    """Patents and startups created are NAMED dashboard fields in the PS, so this
    is mandatory, not a differentiator we chose.

    IP is tracked as declarations and never adjudicated (decision 19). We record
    who filed what and its status. We do not decide who owns it.

    At GL Bajaj this surface lands on a real office that already exists — the
    institution has an IPR Cell — rather than on an invented one.
    """

    __tablename__ = "ip_declarations"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id"), nullable=False, index=True
    )
    kind = db.Column(db.String(40), nullable=False)  # IP_KINDS
    status = db.Column(db.String(32), nullable=False, default="disclosed")  # IP_STATUSES
    title = db.Column(db.String(300), nullable=False)
    filed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    reference = db.Column(db.String(120))  # application number, where one exists
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)


class Startup(db.Model):
    """"Startups created" is a required dashboard metric in PS component 6.

    NOTE: architecture doc §7 does not define this table, but §6 of the PS names
    "patents, startups created" as dashboard fields and CLAUDE.md's component 7
    list repeats it. IPDeclaration covers patents; nothing covered startups.
    Added here and flagged rather than left as a metric with no row behind it —
    a dashboard number with nothing to count is exactly the fabrication the
    integrity rule forbids.
    """

    __tablename__ = "startups"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id"), nullable=False, index=True
    )
    name = db.Column(db.String(300), nullable=False)
    registered_on = db.Column(db.Date)
    reference = db.Column(db.String(120))  # CIN / DPIIT number, where one exists
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)


class Outcome(db.Model):
    """Defaults to awaiting_data and STAYS there until real evidence arrives.

    No service path may set `verified` without evidence. On the dashboard, impact
    reads "awaiting data" rather than a number nobody measured.
    """

    __tablename__ = "outcomes"

    id = db.Column(db.Integer, primary_key=True)
    # unique: two outcome rows would double-count on the dashboard and could
    # disagree with each other — one "verified", one "awaiting_data" — with no
    # way for a reader to tell which is authoritative. Project.proposal_id and
    # Team.proposal_id already use this one-per-parent shape.
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id"), nullable=False, unique=True
    )
    before_indicator = db.Column(db.Text)
    after_indicator = db.Column(db.Text)
    status = db.Column(db.String(32), nullable=False, default="awaiting_data")
    verified_at = db.Column(db.DateTime(timezone=True))
