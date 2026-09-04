"""What people report, and how those reports gather into a pattern.

Q6: there is no separate grievance track. One intake, one pool, two consumers.
EVERY report is accepted — never rejected for being alone, never edited, never
overwritten. A single report simply never reaches a university on its own; the
board is protected by the promotion criteria, not by rejecting people.
"""

from __future__ import annotations

from geoalchemy2 import Geography
from pgvector.sqlalchemy import Vector
from sqlalchemy.orm import validates

from ..constants import EMBED_DIMENSION
from ..extensions import db
from .shared import now

REPORT_STATUSES = ("open", "clustered", "promoted", "resolved", "recurred")

# "distinct" is not a failure. When a reporter says "no, that is a different
# problem", that answer is itself data: two distinct things at one location.
REPORT_LINK_KINDS = ("corroborates", "distinct")


class Report(db.Model):
    __tablename__ = "reports"

    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    region_id = db.Column(db.Integer, db.ForeignKey("regions.id"), index=True)
    domain_id = db.Column(db.Integer, db.ForeignKey("domains.id"), index=True)

    raw_text = db.Column(db.Text, nullable=False)
    language = db.Column(db.String(16))  # en | hi | hinglish
    # THE SPATIAL INDEX IS DECLARED EXPLICITLY, and spatial_index=False turns off
    # GeoAlchemy2's automatic one. Both halves are required and here is why:
    #   - left to itself, GeoAlchemy2 creates the GiST index via a DDL listener
    #     on table creation AND Alembic emits its own CREATE INDEX -> the two
    #     collide with DuplicateTable, every single time anyone regenerates;
    #   - suppressing the listener alone leaves the index out of the model
    #     metadata, so the NEXT autogenerate emits DROP INDEX and silently
    #     removes it -- taking PostGIS performance on the district dashboard
    #     and the density promotion signal with it.
    # Declaring it here puts it in metadata exactly once: Alembic sees it on
    # both sides, creates it once, and reports no drift.
    location = db.Column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=False)
    )
    status = db.Column(db.String(32), nullable=False, default="open", index=True)
    embedding = db.Column(Vector(EMBED_DIMENSION))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    # Set when an officer marks the underlying problem repaired. A report that
    # arrives at the same place AFTER this is the strongest promotion signal
    # there is: a systemic fault is a fault that survives its own repair.
    resolved_at = db.Column(db.DateTime(timezone=True))

    cluster_id = db.Column(db.Integer, db.ForeignKey("clusters.id"), index=True)

    __table_args__ = (
        db.Index("idx_reports_location", "location", postgresql_using="gist"),
    )

    @validates("raw_text")
    def _write_once(self, key: str, value: str) -> str:
        """Raw citizen input is write-once (invariant).

        Clarification rounds update structured fields; they never overwrite what
        the person originally said. Enforced here rather than by care, because
        this is the one field where a silent overwrite destroys evidence.

        THE HOLE, NAMED RATHER THAN HIDDEN: @validates fires only when the
        attribute is SET on an instance. A bulk update goes straight past it —
        Report.query.filter(...).update({"raw_text": ...}), a Core update(),
        or raw SQL in a seed script all overwrite the column with no error.
        Rule 3 forbids a database trigger as a backstop, so this is the whole
        enforcement there is. **Never bulk-update reports.raw_text.** A
        clarification feature written as a bulk update is the natural way to
        trip this, and it fails with no symptom at all.
        """
        current = getattr(self, "raw_text", None)
        # An identical value is allowed through so that session.merge() works.
        # merge() loads the row (no validator fires) and then re-sets every
        # attribute from the detached instance — which WOULD raise here on a
        # value that never changed, breaking idempotent re-seeding. The
        # invariant is "never overwritten with something else", not "never
        # assigned twice".
        if current is not None and current != value:
            raise ValueError(
                "raw_text is write-once. Update a structured field instead — "
                "never overwrite what the reporter originally said."
            )
        return value


class ReportLink(db.Model):
    """The answer the NEW reporter gave at submission, when shown a near match.

    No cluster or assignment is created silently (invariant). The near match is
    shown to the person submitting, in-session, with its photo: "is this the same
    problem?" Yes writes `corroborates`; no writes `distinct`.
    """

    __tablename__ = "report_links"

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("reports.id"), nullable=False, index=True)
    # Indexed because THIS is the side that gets read. A link is always written
    # new-reporter -> existing-report, so cluster size is counted as
    # WHERE matched_report_id = :id AND kind = 'corroborates'. report_id is the
    # direction almost nothing queries.
    matched_report_id = db.Column(
        db.Integer, db.ForeignKey("reports.id"), nullable=False, index=True
    )
    kind = db.Column(db.String(32), nullable=False)  # REPORT_LINK_KINDS
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    # Cluster size is BOTH a credibility input and a promotion signal, so a
    # duplicate corroboration inflates the score and can trip promotion early.
    # A resubmitted confirmation form is enough to cause it.
    __table_args__ = (
        db.UniqueConstraint("report_id", "matched_report_id", name="uq_report_link_pair"),
    )


class Cluster(db.Model):
    """Several reports of the same thing in the same place.

    Clustering is the conversion mechanism: one pothole is a grievance; forty on
    one stretch after every monsoon is a drainage challenge. This is where a
    complaint becomes a research question.
    """

    __tablename__ = "clusters"

    id = db.Column(db.Integer, primary_key=True)
    region_id = db.Column(db.Integer, db.ForeignKey("regions.id"), index=True)
    domain_id = db.Column(db.Integer, db.ForeignKey("domains.id"), index=True)
    embedding = db.Column(Vector(EMBED_DIMENSION))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    # Report count is NOT a column here. Derived counts are never stored
    # (invariant) — one person filing ten reports must still count as one
    # contributor, and only a query can know that.

    reports = db.relationship("Report", backref="cluster", lazy="select")
