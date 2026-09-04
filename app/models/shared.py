"""Things more than one module needs: geography, domains, evidence, trust, events.

Rule 3 — business rules live in Python, never in the database. These tables store
facts and shape only: primary keys, foreign keys, NOT NULL, uniqueness, types.
No triggers, no stored procedures, no computed columns, no CHECK constraints
encoding policy.

That is why every "kind"/"state" column below is a plain String with its allowed
values listed as a module constant, and NOT a database enum. A database enum
moves a policy decision into the schema, where a migration is needed to change it
and where the service that supposedly owns the rule cannot be read to find it.
"""

from __future__ import annotations

from datetime import datetime, timezone

from geoalchemy2 import Geography
from pgvector.sqlalchemy import Vector

from ..constants import EMBED_DIMENSION
from ..extensions import db


def now() -> datetime:
    """UTC, in Python. Not a server default — see the Rule 3 note above."""
    return datetime.now(timezone.utc)


# ── Vocabularies. Documentation and service-side validation, not DB constraints ──

REGION_LEVELS = ("state", "district", "block", "panchayat", "ward", "village")

# The PS's ten thematic domains, named in the Description section.
DOMAIN_CODES = (
    "education",
    "agriculture",
    "healthcare",
    "water_resources",
    "environment",
    "energy",
    "urban_development",
    "accessibility",
    "public_administration",
    "rural_livelihoods",
)

EVIDENCE_KINDS = ("photo", "video", "document", "audio")

# The six credibility inputs (PS component 2), plus the two attestations the
# Learning Ledger writes. Credibility is a FUNCTION over these rows — there is
# no score column anywhere, by design.
ATTESTATION_SOURCES = (
    "cluster_size",
    "submitter_channel",
    "evidence",
    "community",
    "officer",
    "ai_content_check",  # renders as "not evaluated for this domain" (decision 25)
    "mentor",  # faculty mentor attests to a student's contribution
    "gap_closure",  # industry mentor attests to the PROJECT, never to a named student
)


class Region(db.Model):
    """The region tree. Seeded from data files, never hardcoded (fact 6).

    Self-referencing parent_id, so pointing the same screens at Jharkhand's 24
    districts instead of Greater Noida is a configuration change.
    """

    __tablename__ = "regions"

    id = db.Column(db.Integer, primary_key=True)
    parent_id = db.Column(db.Integer, db.ForeignKey("regions.id"), index=True)
    level = db.Column(db.String(32), nullable=False)  # REGION_LEVELS
    name = db.Column(db.String(200), nullable=False)
    code = db.Column(db.String(64), index=True)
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
    geom = db.Column(
        Geography(geometry_type="GEOMETRY", srid=4326, spatial_index=False)
    )

    __table_args__ = (
        db.Index("idx_regions_geom", "geom", postgresql_using="gist"),
    # Idempotency must not rest on a Python-side read alone. Two concurrent
    # seed runs, or one interrupted between commits, would otherwise duplicate
    # these rows — and a duplicate capability row has embedding NULL, so the
    # next run re-embeds it, spending exactly the Cohere quota the seeder is
    # written to protect.
    # A district name alone is NOT unique in India - Aurangabad, Bilaspur,
        # Hazaribagh and Palamu all recur across states - so the key is
        # (name, level, parent_id). NULLS NOT DISTINCT because a state has no
        # parent, and Postgres would otherwise let "Jharkhand" be inserted twice.
        db.UniqueConstraint(
            "name", "level", "parent_id",
            name="uq_region_in_its_parent",
            postgresql_nulls_not_distinct=True,
        ),
    )


class Domain(db.Model):
    """One of the PS's ten themes. Challenges are classified; institutions are not.

    Institution-to-domain mapping is deliberately absent and its absence is not a
    gap: the routing engine matches on embeddings of capability text, not on a
    domain label. Do not rebuild it.
    """

    __tablename__ = "domains"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(64), nullable=False, unique=True)  # DOMAIN_CODES
    name = db.Column(db.String(120), nullable=False)

    # A DEPARTURE FROM ARCHITECTURE §7, approved by the user 2026-09-02, and
    # flagged here rather than buried — the same treatment decision 36 gave the
    # `startups` table.
    #
    # WHY IT IS NEEDED. Decision 25 keeps the domain classifier in the MVP: it
    # is categorisation, PS component 2 requires it, and it runs on the Cohere
    # embeddings already computed so it costs no ML dependency. But a classifier
    # compares a report against a DESCRIPTION of each domain, and this table
    # carried only a one-word name. There was nothing on the document side of
    # the comparison. Embedding the bare word "Healthcare" against a paragraph
    # of someone's complaint is the short-generic-string failure decision 40
    # already measured on capability rows, where bare names like "Institute
    # Industry Cell" WON challenges they had nothing to do with.
    #
    # The text is HAND-AUTHORED, and that is legitimate on exactly the terms
    # decision 38 set for capability text: authored data is fine, a fabricated
    # computation is not. It is a matching input and never a displayed claim —
    # the screen shows the domain NAME, never this description.
    description = db.Column(db.Text)
    embedding = db.Column(Vector(EMBED_DIMENSION))


class Evidence(db.Model):
    """Photos, videos and documents, attached to a report or a deliverable.

    subject_type/subject_id is a plain pair, not SQLAlchemy polymorphism —
    services query it explicitly.
    """

    __tablename__ = "evidence"

    id = db.Column(db.Integer, primary_key=True)
    subject_type = db.Column(db.String(40), nullable=False)
    subject_id = db.Column(db.Integer, nullable=False)
    kind = db.Column(db.String(32), nullable=False)  # EVIDENCE_KINDS
    path = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    __table_args__ = (db.Index("ix_evidence_subject", "subject_type", "subject_id"),)


class Attestation(db.Model):
    """One trust source's answer about one subject. THE credibility mechanism.

    Credibility is derived, never stored (invariant). Each source writes a row
    here and the score is a function over these rows, so a seventh trust source
    is a new function — not a schema change.

    `value` is nullable ON PURPOSE. The AI content check has no answer for our
    domains and must render as "not evaluated for this domain" rather than as a
    number. NULL is a first-class value here, not missing data.
    """

    __tablename__ = "attestations"

    id = db.Column(db.Integer, primary_key=True)
    subject_type = db.Column(db.String(40), nullable=False)
    subject_id = db.Column(db.Integer, nullable=False)
    source_kind = db.Column(db.String(40), nullable=False)  # ATTESTATION_SOURCES
    value = db.Column(db.Float)  # NULL = not evaluated. Never fabricate one.
    note = db.Column(db.Text)  # human-authored where a human wrote it
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    __table_args__ = (
        db.Index("ix_attestations_subject", "subject_type", "subject_id"),
        # Credibility is a FUNCTION over these rows, so a duplicate row is a
        # silently inflated score — a confident number with nothing behind it,
        # and unlike a stored column there is nowhere to notice it. A
        # double-clicked officer tick or a retried request is enough.
        # nulls_not_distinct matters: the machine-written sources (cluster_size,
        # ai_content_check) have actor_id NULL, and Postgres treats NULLs as
        # distinct by default, which would let them duplicate freely.
        db.UniqueConstraint(
            "subject_type",
            "subject_id",
            "source_kind",
            "actor_id",
            name="uq_attestation_once_per_source",
            postgresql_nulls_not_distinct=True,
        ),
    )


class EventLog(db.Model):
    """Append-only. Every notification and the whole Learning Ledger derive from it."""

    __tablename__ = "event_log"

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True)
    subject_type = db.Column(db.String(40), nullable=False)
    subject_id = db.Column(db.Integer, nullable=False)
    verb = db.Column(db.String(60), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    __table_args__ = (db.Index("ix_event_subject", "subject_type", "subject_id"),)


class Notification(db.Model):
    """One event, delivered to one person. In-app only in the MVP (decision 19).

    Delivery goes through channels/, so WhatsApp/SMS is a second file later.
    """

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    event_id = db.Column(db.Integer, db.ForeignKey("event_log.id"), nullable=False)
    read_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)

    # "If ten people reported it, all ten are told" is a fan-out, and a retried
    # fan-out must not tell anyone twice. Without this the feed has no way to
    # deduplicate, and with no created_at it could only order by surrogate id.
    __table_args__ = (
        db.UniqueConstraint("user_id", "event_id", name="uq_notification_once"),
    )


class Message(db.Model):
    """Threaded messaging on a project — screen 14, PS component 7.

    NOTE: architecture doc §7 defines this table but §3's model-file list does not
    assign it a home. Placed here beside EventLog and Notification because
    component 7 is "notification AND communication" and screen 14 lives in
    shared/. Flagged rather than decided silently.
    """

    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=False, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=now)
