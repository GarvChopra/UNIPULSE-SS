"""Who is on the platform, and what the institutions and partners can actually do.

Seven roles, six login types. Two type fields absorb eleven of the sixteen actor
labels the PS names — that is why this file is short.

Two naming traps, both of which have caused confusion before:
  · "District officer" is NOT a role. It is a government officer with
    scoped_region_id set. One role, one login.
  · "Mentor" is NOT a role. It is a project_mentors row (see proposals.py).
"""

from __future__ import annotations

from pgvector.sqlalchemy import Vector

from ..constants import EMBED_DIMENSION
from ..extensions import db

ROLES = (
    "citizen",
    "student",
    "faculty",
    "university_admin",  # Innovation Cell / IIC / R&D office
    "industry_partner",
    "government_officer",  # the only role spanning all three modules
)

# A citizen submitting on behalf of a body. Same form, different default trust
# weight — institutional submitters are not a separate flow.
ORGANISATION_TYPES = ("citizen", "pri", "ulb", "department")

# All six partner types the PS names. Type differences are FORM DEFAULTS, not six
# modules. Research institutions and innovation hubs are partner types carrying a
# capability profile, so the engine can match them from either side (decision 16).
PARTNER_TYPES = (
    "industry",
    "startup",
    "msme",
    "csr_organisation",
    "research_institution",
    "innovation_hub",
)

# All seven values the CSV actually uses. matching.LEVEL_NOTE knows the same
# seven; when these two disagree, a validator written against this constant
# rejects rows the seeder legitimately wrote.
CAPABILITY_LEVELS = (
    "department", "school", "programme", "centre", "centre of excellence",
    "institute", "cell",
)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    role = db.Column(db.String(40), nullable=False, index=True)  # ROLES
    email = db.Column(db.String(255), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(200), nullable=False)
    region_id = db.Column(db.Integer, db.ForeignKey("regions.id"))

    # Citizens and institutional submitters. Drives the submitter_channel
    # credibility input — it never gates anything.
    organisation_type = db.Column(db.String(40))  # ORGANISATION_TYPES
    organisation_name = db.Column(db.String(200))

    # Students, faculty and university admins belong to an institution.
    institution_id = db.Column(db.Integer, db.ForeignKey("institutions.id"), index=True)
    # An industry_partner account acts for a partner.
    partner_id = db.Column(db.Integer, db.ForeignKey("partners.id"), index=True)
    # A government officer is scoped to a district or department. This is what
    # makes "district officer" a field rather than a role.
    scoped_region_id = db.Column(db.Integer, db.ForeignKey("regions.id"))


class Institution(db.Model):
    """A university or college. Seeded from data files — there is no profile editor."""

    __tablename__ = "institutions"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(300), nullable=False, unique=True)
    region_id = db.Column(db.Integer, db.ForeignKey("regions.id"), index=True)
    website = db.Column(db.String(300))


class InstitutionCapability(db.Model):
    """What an institution can actually do — the document side of the routing engine.

    `level` is recorded and never smoothed. A reason sentence must be able to say
    it matched at "Civil Engineering — Geotechnical, Geomatics" rather than at
    "School of Engineering", because the admin reading it is weighing fit and an
    honest reason beats a confident one.

    The embedding is built with input_type="search_document" (see constants.py).
    Flipping that direction produces meaningless numbers that still look like
    scores.
    """

    __tablename__ = "institution_capabilities"

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(
        db.Integer, db.ForeignKey("institutions.id"), nullable=False, index=True
    )
    level = db.Column(db.String(32), nullable=False)  # CAPABILITY_LEVELS
    name = db.Column(db.String(300), nullable=False)
    specialisations = db.Column(db.Text)
    capability_text = db.Column(db.Text, nullable=False)  # what gets embedded
    embedding = db.Column(Vector(EMBED_DIMENSION))
    source_url = db.Column(db.String(500))  # primary source, per the data standard

    # Idempotency must not rest on a Python-side read alone. Two concurrent
    # seed runs, or one interrupted between commits, would otherwise duplicate
    # these rows — and a duplicate capability row has embedding NULL, so the
    # next run re-embeds it, spending exactly the Cohere quota the seeder is
    # written to protect.
    __table_args__ = (
        db.UniqueConstraint("institution_id", "name", name="uq_capability_per_institution"),
    )


class Partner(db.Model):
    """Industry, startup, MSME, CSR org, research lab or innovation hub.

    Matched against a proposal's DECLARED GAPS, not against the challenge's
    domain — the same engine, run a second time (decision 8).
    """

    __tablename__ = "partners"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(300), nullable=False, unique=True)
    partner_type = db.Column(db.String(40), nullable=False)  # PARTNER_TYPES
    capability_text = db.Column(db.Text, nullable=False)
    embedding = db.Column(Vector(EMBED_DIMENSION))
    region_id = db.Column(db.Integer, db.ForeignKey("regions.id"))

    # Seeded partners must be labelled illustrative on screen. An existing MoU is
    # not a commitment to this platform, and claiming otherwise is a fabrication.
    is_illustrative = db.Column(db.Boolean, nullable=False, default=False)
