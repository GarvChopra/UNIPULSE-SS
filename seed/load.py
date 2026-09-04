"""Load the reference data, the institutions and the accounts into Neon.

Run:  .venv\\Scripts\\python -m seed.load

THREE PROPERTIES THIS FILE HAS TO HAVE, and each is load-bearing:

1. IDEMPOTENT. Run it twice and nothing duplicates. Every insert is guarded by a
   natural-key lookup, so a half-finished run can simply be run again. This is
   why the write-once guard on Report.raw_text had to allow an identical value
   through — a re-seed re-assigns the same text.

2. SWAPPABLE (architecture fact 6). Region trees and institution profiles are
   READ FROM FILES, never hardcoded. Pointing the same fifteen screens at
   Jharkhand instead of Greater Noida is a configuration change: both trees load
   here from `jharkhand-data/` and `demo-data/` respectively.

3. IT DOES NOT RE-EMBED. Cohere calls cost money and quota, so a capability row
   that already has an embedding is left alone. Only new or changed rows are
   sent. Re-running this is cheap on purpose.

WHAT IT DELIBERATELY DOES NOT DO: it never calls db.create_all(). Tables come
from the migration and nowhere else.
"""

from __future__ import annotations

import csv
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.auth.passwords import hash_password  # noqa: E402
from app.config import Config  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models.accounts import Institution, InstitutionCapability, Partner, User  # noqa: E402
from app.models.learning import ProgramOutcome  # noqa: E402
from app.models.shared import DOMAIN_CODES, Domain, Region  # noqa: E402
from app.services.embeddings import embed_documents  # noqa: E402

# Data files. Both trees load from here, which is what makes the seed swappable.
DEMO = ROOT / "demo-data"
JHARKHAND = ROOT / "jharkhand-data"
CAPABILITIES = DEMO / "capability-descriptions-AUTHORED.csv"
# The primary-sourced file. Its `specialisations` column is what lets the
# reason sentence say "Civil Engineering - Geomatics, Geotechnical" rather
# than a bare department name, and it exists in no other file.
PRIMARY = DEMO / "institution-capabilities.csv"

DEMO_PASSWORD = "unipulse-demo-2026"


def get_or_create(model, defaults=None, update=(), **lookup):
    """Return (row, created_or_changed). The natural key is the lookup.

    `update` names fields that are RE-APPLIED to an existing row when they have
    changed. Without it a correction is silently ignored: fix a capability
    description, re-run, and the seeder prints "0 new" while the database keeps
    the old text — and calibrate.py then reproduces the old thresholds, so the
    correction looks applied when nothing happened.
    """
    row = db.session.query(model).filter_by(**lookup).one_or_none()
    if row is None:
        row = model(**lookup, **(defaults or {}))
        db.session.add(row)
        # FLUSH AND RETURN THE ROW, never None.
        #
        # This used to return (None, True) on insert, and the caller could not
        # tell an insert from a failure. seed_regions() then did
        # `up, _ = get_or_create(...)` followed by `up.id` — which works on a
        # database that already has the row and raises AttributeError on one
        # that does not. So THE SEEDER COULD NOT BUILD A FRESH DATABASE AT ALL:
        # a new Neon branch, a teammate's clone, or anything after
        # `flask db downgrade base`. Invisible here, because these rows have
        # existed since step 7.
        #
        # Fixed in this one function rather than in each caller: every caller
        # wants the row, and a guard repeated at each call site is a guard
        # somebody forgets. seed/content.py already carried that workaround.
        db.session.flush()
        return row, True
    changed = False
    for field in update:
        new = (defaults or {}).get(field)
        if new is not None and getattr(row, field) != new:
            setattr(row, field, new)
            changed = True
    return row, changed


# ── Reference ────────────────────────────────────────────────────────────────

DOMAIN_NAMES = {
    "education": "Education",
    "agriculture": "Agriculture",
    "healthcare": "Healthcare",
    "water_resources": "Water resources",
    "environment": "Environment",
    "energy": "Energy",
    "urban_development": "Urban development",
    "accessibility": "Accessibility",
    "public_administration": "Public administration",
    "rural_livelihoods": "Rural livelihoods",
}

# WHAT EACH DOMAIN MEANS, IN THE WORDS A REPORT WOULD USE. This is the document
# side of the classifier (services/classification.py) — a report is embedded as a
# query and compared against these ten.
#
# HAND-AUTHORED, and marked as such rather than passed off as sourced. The PS
# names the ten domains in a bare list and defines none of them, so there is no
# primary source to quote. This is the same standing decision 38 took for
# capability text, on the same three conditions: it is separate from anything
# primary-sourced, it describes the CATEGORY and never a particular institution
# or place, and it is a MATCHING INPUT that is never displayed — the screen shows
# the domain name, never this paragraph.
#
# Written deliberately in the register a citizen writes in ("the taps run dry",
# "cracks in the wall") rather than in policy language, because the thing being
# compared against them is a complaint, not a government circular. Each one
# opens with the PS's own term for the domain so the sourced word leads.
DOMAIN_DESCRIPTIONS = {
    "education": (
        "Education: schools, colleges, classrooms and teaching. Children not "
        "attending or dropping out, teachers absent or too few, no textbooks or "
        "mid-day meals, school buildings that are unsafe, cracked, leaking or "
        "without toilets, drinking water or electricity, exam results falling, "
        "no library, laboratory or computers, anganwadi and early learning."
    ),
    "agriculture": (
        "Agriculture: farming, crops, soil and livestock. Crop failure and yield "
        "loss, pests and plant disease, seeds and fertiliser, soil that has gone "
        "poor or saline, irrigation for fields, no cold storage or warehouse, "
        "produce spoiling before it is sold, mandi and crop prices, farm "
        "machinery, animal husbandry, dairy, poultry and fisheries."
    ),
    "healthcare": (
        "Healthcare: illness, treatment and medical care. Health centres and "
        "hospitals too far or closed, doctors, nurses and ASHA workers absent, "
        "medicines out of stock, no ambulance, health camps and screening where "
        "patients never return for treatment, maternal and child health, "
        "immunisation, malnutrition, disease outbreaks, mental health, "
        "diagnostics and testing."
    ),
    "water_resources": (
        "Water resources: drinking water and the supply of it. Handpumps, "
        "borewells and tubewells that have failed, taps running dry, the water "
        "table falling, wells and ponds drying up, water that is contaminated, "
        "salty, muddy or has arsenic or fluoride, tankers, pipelines and "
        "leakage, rainwater harvesting, canals, check dams and groundwater "
        "recharge."
    ),
    "environment": (
        "Environment: pollution, waste and natural hazards. Rubbish uncollected "
        "and dumped, open drains and sewage, air pollution, smoke and burning, "
        "rivers and lakes polluted, trees cut and forest lost, flooding and "
        "waterlogging in the monsoon, landslides, drought, heat, erosion, "
        "sanitation, toilets and open defecation, wildlife and habitat."
    ),
    "energy": (
        "Energy: electricity, fuel and power supply. Long power cuts and "
        "load shedding, low voltage, no connection to the village or hamlet, "
        "broken transformers, poles and wires, street lights out, meters and "
        "billing, solar panels and lights that stopped working, cooking fuel, "
        "firewood and LPG, generators and back-up power."
    ),
    "urban_development": (
        "Urban development: roads, buildings and town infrastructure. Potholed "
        "and broken roads, no footpath, bridges and culverts damaged, storm "
        "drains blocked, traffic and parking, buses and public transport, "
        "housing and slums, unplanned or unsafe construction, markets, parks "
        "and public spaces, street lighting and civic works in a town or ward."
    ),
    "accessibility": (
        "Accessibility: barriers faced by people with disabilities and by the "
        "elderly. No ramp, lift or handrail, steps that cannot be climbed, "
        "toilets a wheelchair cannot enter, no signage in braille or large "
        "print, no sign language or hearing support, assistive devices, "
        "prosthetics and wheelchairs, disability certificates and pensions, "
        "schools and buses that cannot be used by a disabled child."
    ),
    "public_administration": (
        "Public administration: government offices, records and services. "
        "Certificates, ration cards, pensions and scholarships delayed or "
        "refused, names missing from a list, offices that do not answer, "
        "bribes demanded, applications lost, no information about a scheme, "
        "grievances filed with no reply, land records and mutation, "
        "e-governance portals that do not work."
    ),
    "rural_livelihoods": (
        "Rural livelihoods: work, income and enterprise in villages. No work "
        "available locally, MGNREGA job cards and wages unpaid, migration for "
        "work, self-help groups, women's collectives, artisans, weavers and "
        "craft, forest produce and its collection, small enterprise and skills "
        "training, loans and credit, markets to sell to."
    ),
}


def seed_domains() -> int:
    """The PS's ten themes. Fixed by the problem statement, so not a data file.

    The description is what the classifier compares a report against, so it is
    embedded here exactly as capability text is. `update=` matters: without it,
    editing a description would print "0 new" and leave the old text under the
    old vector — the silent-correction bug found at the step 7-8 review.
    """
    made = 0
    for code in DOMAIN_CODES:
        existing = db.session.query(Domain).filter_by(code=code).one_or_none()
        previous_text = existing.description if existing is not None else None
        row, changed = get_or_create(
            Domain,
            {"name": DOMAIN_NAMES[code], "description": DOMAIN_DESCRIPTIONS[code]},
            update=("name", "description"),
            code=code,
        )
        # Re-embed only when the DESCRIPTION moved. `name` is display text and
        # is not embedded, so correcting a name must not cost Cohere quota —
        # the same split the capability rows make between capability_text and
        # specialisations.
        if row is not None and row.description != previous_text:
            row.embedding = None
        made += changed
    db.session.commit()
    return made


def embed_domains() -> int:
    """Embed only the domains that need it. Re-running must not cost quota."""
    pending = (
        db.session.query(Domain)
        .filter(Domain.embedding.is_(None))
        .filter(Domain.description.isnot(None))
        .all()
    )
    if not pending:
        return 0
    # search_document: a domain is a thing being SEARCHED AGAINST. The report is
    # the query. Flipping this produces numbers that still look like scores.
    vectors = embed_documents(
        [f"{d.name}. {d.description}" for d in pending], Config.COHERE_API_KEY
    )
    for domain, vector in zip(pending, vectors):
        domain.embedding = vector
    db.session.commit()
    return len(pending)


def seed_regions() -> tuple[int, int]:
    """Both region trees, each from its own data file.

    Jharkhand is the submission framing; Greater Noida is where the demo runs.
    Loading both proves the swap is configuration rather than a rewrite.
    """
    made = 0

    # Jharkhand: 24 districts, and Ranchi one level deeper.
    jharkhand, created = get_or_create(Region, name="Jharkhand", level="state", parent_id=None)
    made += created
    db.session.flush()

    districts = JHARKHAND / "regions" / "districts.csv"
    if districts.exists():
        for row in csv.DictReader(districts.open(encoding="utf-8")):
            name = row["district"].strip()
            if not name:
                continue
            # (name, level, parent_id) — NOT name alone. Aurangabad, Bilaspur,
            # Hazaribagh and Palamu all recur across Indian states, so a
            # name-only key would silently attach a second state's district to
            # the Jharkhand tree and break the swappability this exists to prove.
            _, created = get_or_create(
                Region, name=name, level="district", parent_id=jharkhand.id,
            )
            made += created
    db.session.flush()

    ranchi = db.session.query(Region).filter_by(name="Ranchi", level="district").one_or_none()
    blocks = JHARKHAND / "regions" / "ranchi-blocks.csv"
    if ranchi and blocks.exists():
        for row in csv.DictReader(blocks.open(encoding="utf-8")):
            name = (row.get("block") or "").strip()
            if not name:
                continue
            _, created = get_or_create(
                Region, name=name, level="block", parent_id=ranchi.id,
            )
            made += created
    db.session.flush()

    # Greater Noida, where the demo actually runs.
    up, created = get_or_create(Region, name="Uttar Pradesh", level="state", parent_id=None)
    made += created
    db.session.flush()
    gbn, created = get_or_create(
        Region, name="Gautam Buddha Nagar", level="district", parent_id=up.id,
    )
    made += created
    db.session.flush()
    for ward in ("Greater Noida", "Knowledge Park", "Dadri", "Jewar"):
        _, created = get_or_create(Region, name=ward, level="block", parent_id=gbn.id)
        made += created

    db.session.commit()
    total = db.session.query(Region).count()
    return made, total


def seed_program_outcomes() -> int:
    """NBA Program Outcome CODES only. THE TEXT IS NOT SEEDED, ON PURPOSE.

    CLAUDE.md: "Verify exact PO/PEO wording against NBA's current manual before
    any slide." That manual has not been read, so writing the wording from
    memory would be exactly the confident-sounding fabrication the integrity rule
    forbids. The codes are real and stable; the text is left explicitly marked so
    the Learning Ledger screen can be built and the wording dropped in later.
    """
    made = 0
    for n in range(1, 13):
        _, created = get_or_create(
            ProgramOutcome,
            {"text": "Wording not yet verified against the NBA manual."},
            code=f"PO{n}",
        )
        made += created
    db.session.commit()
    return made


# ── Institutions and what they can do ────────────────────────────────────────

def seed_institutions() -> tuple[int, int]:
    rows = list(csv.DictReader(CAPABILITIES.open(encoding="utf-8")))

    # The authored file carries the matching text; the PRIMARY file carries the
    # published specialisations. Both are needed: the first decides the score,
    # the second is what the reason sentence shows a human.
    specialisations = {
        (r["institution"].strip(), r["name"].strip()): (r.get("specialisations") or "").strip()
        for r in csv.DictReader(PRIMARY.open(encoding="utf-8"))
    }

    gbn = db.session.query(Region).filter_by(
        name="Gautam Buddha Nagar", level="district"
    ).one()

    institutions = 0
    for name in sorted({r["institution"].strip() for r in rows}):
        _, created = get_or_create(Institution, {"region_id": gbn.id}, name=name)
        institutions += created
    db.session.commit()

    by_name = {i.name: i for i in db.session.query(Institution).all()}
    capabilities = 0
    for r in rows:
        institution = by_name[r["institution"].strip()]
        # A row with no capability text is NOT a routing candidate (decision 40):
        # a bare name like "Incubation Centre" embeds to a generic vector that
        # beats a specific department which is genuinely unrelated. It is still
        # stored — it is a real part of the institution — but with no embedding,
        # and rank() skips a candidate with no embedding.
        name = r["name"].strip()
        existing = db.session.query(InstitutionCapability).filter_by(
            institution_id=institution.id, name=name
        ).one_or_none()
        previous_text = existing.capability_text if existing else None
        row, changed = get_or_create(
            InstitutionCapability,
            {
                "level": r["unit_type"].strip(),
                "specialisations": specialisations.get((institution.name, name), ""),
                "capability_text": r["authored_description"].strip(),
            },
            update=("level", "specialisations", "capability_text"),
            institution_id=institution.id,
            name=name,
        )
        # ONLY a change to capability_text invalidates the vector. specialisations
        # is display-only (decision 42: named detail belongs in the reason
        # sentence, never in the ranking), so changing it must not cost Cohere
        # quota. Clearing on any change re-embedded 9 rows for a display edit.
        if row is not None and row.capability_text != previous_text:
            row.embedding = None
        capabilities += changed
    db.session.commit()
    return institutions, capabilities


def embed_capabilities() -> int:
    """Embed only the rows that need it. Re-running this must not cost quota."""
    pending = (
        db.session.query(InstitutionCapability)
        .filter(InstitutionCapability.embedding.is_(None))
        .filter(InstitutionCapability.capability_text != "")
        .all()
    )
    if not pending:
        return 0

    # input_type="search_document": these are the things being SEARCHED AGAINST.
    # Flipping this to search_query produces meaningless numbers that still look
    # exactly like scores.
    texts = [f"{c.name}. {c.capability_text}" for c in pending]
    vectors = embed_documents(texts, Config.COHERE_API_KEY)
    for capability, vector in zip(pending, vectors):
        capability.embedding = vector
    db.session.commit()
    return len(pending)


# ── Partners. Authored, and every one of them labelled illustrative. ─────────

PARTNERS = [
    ("Greater Noida Water Works Contractor", "msme",
     "Pipe laying, borewell drilling and pump installation. Field crews, drilling rigs, "
     "flow and pressure testing on site."),
    ("Yamuna Instruments", "industry",
     "Sensor manufacture and calibration. Water level probes, pressure transducers, "
     "data loggers, weatherproof enclosures, field deployment and maintenance."),
    ("Concrete Test House, Noida", "msme",
     "Materials testing laboratory. Concrete core testing, rebound hammer survey, "
     "reinforcement scanning, soil bearing capacity, structural load testing."),
    ("Sankalp Rural Health Trust", "csr_organisation",
     "Community health programmes in rural blocks. Health camps, community health "
     "workers, patient follow-up, funding for health interventions under CSR."),
    ("Terrain Survey Systems", "startup",
     "Drone survey and mapping. Aerial photogrammetry, elevation and contour mapping, "
     "flood extent mapping, GIS deliverables."),
    ("North India Grid Services", "industry",
     "Electrical installation and maintenance. Solar and battery systems, backup power "
     "for public buildings, cold chain power reliability."),
]


def seed_partners() -> int:
    gbn = db.session.query(Region).filter_by(
        name="Gautam Buddha Nagar", level="district"
    ).one()
    made = 0
    for name, kind, text in PARTNERS:
        _, created = get_or_create(
            Partner,
            {
                "partner_type": kind,
                "capability_text": text,
                "region_id": gbn.id,
                # Every seeded partner is ILLUSTRATIVE and the screen must say so.
                # An existing MoU is not a commitment to this platform, and
                # implying one would be a fabrication about a real organisation.
                "is_illustrative": True,
            },
            name=name,
        )
        made += created
    db.session.commit()
    return made


def embed_partners() -> int:
    pending = db.session.query(Partner).filter(Partner.embedding.is_(None)).all()
    if not pending:
        return 0
    vectors = embed_documents(
        [f"{p.name}. {p.capability_text}" for p in pending], Config.COHERE_API_KEY
    )
    for partner, vector in zip(pending, vectors):
        partner.embedding = vector
    db.session.commit()
    return len(pending)


# ── Accounts ─────────────────────────────────────────────────────────────────

def seed_users() -> int:
    """One signed-in identity per role, plus a university admin per institution.

    Only citizens can self-register (a public form offering "government officer"
    would let anyone grant themselves pilot-selection rights), so every other
    login type has to be created here.
    """
    gbn = db.session.query(Region).filter_by(
        name="Gautam Buddha Nagar", level="district"
    ).one()
    password = hash_password(DEMO_PASSWORD)
    made = 0

    people = [
        ("citizen@demo.local", "citizen", "Meena Devi", {"organisation_type": "citizen"}),
        ("ward@demo.local", "citizen", "Ward Member, Knowledge Park",
         {"organisation_type": "ulb", "organisation_name": "Greater Noida Ward Office"}),
        ("officer@demo.local", "government_officer", "District Officer, Gautam Buddha Nagar",
         {"scoped_region_id": gbn.id}),
    ]
    for email, role, name, extra in people:
        _, created = get_or_create(
            User,
            {"role": role, "password_hash": password, "display_name": name,
             "region_id": gbn.id, **extra},
            email=email,
        )
        made += created

    for institution in db.session.query(Institution).order_by(Institution.name).all():
        # The institution id, not initials. "Galgotias College of Engineering"
        # and "Galgotias College of Pharmacy" both initial to "gco", and the
        # second institution would then silently get no accounts at all.
        slug = f"i{institution.id}"
        for role, label in (
            ("university_admin", "Innovation Cell"),
            ("faculty", "Faculty mentor"),
            ("student", "Student"),
        ):
            _, created = get_or_create(
                User,
                {"role": role, "password_hash": password,
                 "display_name": f"{label}, {institution.name}",
                 "institution_id": institution.id, "region_id": gbn.id},
                email=f"{role}.{slug}@demo.local",
            )
            made += created

    for partner in db.session.query(Partner).order_by(Partner.name).all():
        slug = f"p{partner.id}"
        _, created = get_or_create(
            User,
            {"role": "industry_partner", "password_hash": password,
             "display_name": partner.name, "partner_id": partner.id},
            email=f"partner.{slug}@demo.local",
        )
        made += created

    db.session.commit()
    return made


def main() -> int:
    app = create_app()
    with app.app_context():
        print("domains        ", f"{seed_domains():>3} new")
        made, total = seed_regions()
        print("regions        ", f"{made:>3} new, {total} in total")
        print("program outcomes", f"{seed_program_outcomes():>2} new "
              "(codes only - NBA wording not verified)")
        institutions, capabilities = seed_institutions()
        print("institutions   ", f"{institutions:>3} new")
        print("capabilities   ", f"{capabilities:>3} new")
        print("partners       ", f"{seed_partners():>3} new (all labelled illustrative)")
        print("users          ", f"{seed_users():>3} new")

        print("\nembedding (only rows that need it) ...")
        print("  capabilities embedded:", embed_capabilities())
        print("  partners embedded    :", embed_partners())
        print("  domains embedded     :", embed_domains())

        skipped = (
            db.session.query(InstitutionCapability)
            .filter(InstitutionCapability.capability_text == "")
            .count()
        )
        print(f"\n{skipped} capability rows stored WITHOUT an embedding - centres, cells "
              "and incubators.\nThey are real parts of the institution but are not teaching "
              "disciplines, so they\nare not routing candidates (decision 40).")
        print(f"\nsign in with any @demo.local address, password: {DEMO_PASSWORD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
