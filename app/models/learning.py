"""The Learning Ledger's only stored rows — and there are deliberately very few.

The ledger itself is DERIVED, like the credibility score: it is assembled from
events the student already generates, plus mentor attestations (in shared.py),
plus the three reflections below. THERE IS NO learning_ledger TABLE. If one
appears, that is the bug.

The theme is Smart Education, so the deliverable is student learning. A task
board would prove a student was busy; it would not prove learning. That absence
is a design decision and should be said out loud in the demo, not hidden.

The ledger is student- and college-visible. NEVER industry-visible.
"""

from __future__ import annotations

from ..extensions import db
from .shared import now

# Captured at transitions, not on a form nobody fills in.
#   proposal      "what do you not know yet?"  -- this IS proposals.declared_gaps;
#                 one field, two consumers. A Reflection row of this kind is only
#                 written where a student answers it outside a proposal.
#   mid_milestone "what did you get wrong in your first assumption?"
#   close         "what can you now do that you couldn't before?"
PROMPT_KINDS = ("proposal", "mid_milestone", "close")


class Reflection(db.Model):
    """STUDENT-AUTHORED ONLY.

    The human-authored invariant governs this table absolutely: AI may summarise
    a reflection for display; it may never originate one. drafting.py is never
    called on this text. A generated reflection is a fabricated learning outcome,
    which is the worst thing this platform could produce.
    """

    __tablename__ = "reflections"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    project_id = db.Column(
        db.Integer, db.ForeignKey("projects.id"), nullable=False, index=True
    )
    prompt_kind = db.Column(db.String(32), nullable=False)  # PROMPT_KINDS
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    __table_args__ = (
        db.UniqueConstraint("user_id", "project_id", "prompt_kind", name="uq_reflection"),
    )


class ProgramOutcome(db.Model):
    """NBA Program Outcomes. Reference data, seeded from a file.

    POs are ATTAINED AT GRADUATION and can be evidenced from project
    participation. PEOs are 3-5 year post-graduation objectives and can only be
    CONTRIBUTED TOWARD, never evidenced by this platform.

    Keep that distinction visible on screen — it is the difference between honest
    and oversold, and a judge from an accreditation background will know it.

    (Verify the exact PO wording against NBA's current manual before any slide.)
    """

    __tablename__ = "program_outcomes"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(16), nullable=False, unique=True)  # PO1 ... PO12
    text = db.Column(db.Text, nullable=False)

    # The PO mapping is NOT a table. Which outcomes a student evidenced is
    # derived per request from their events, deliverables and attestations, with
    # the triggering evidence shown beside each one. A stored mapping would be a
    # claim with nothing behind it.
