"""The demo narrative: reports, the challenge they become, and what follows.

Run:  .venv\\Scripts\\python -m seed.content      (after `python -m seed.load`)

EVERYTHING HERE IS AUTHORED, and that is legitimate. `CLAUDE.md`: "Seed content.
Never fake computation. Hand-authored DATA is legitimate... but anything derived
must compute from real rows." So:

  AUTHORED  the six reports, the draft challenge statement, three proposals,
            team composition, milestones, the industry offer, the reflections.
            Nothing on screen claims these are real events.
  COMPUTED  the credibility score (a function over the attestation rows written
            below), the routing match and its reason sentence, the promotion
            decision, every dashboard number. None of those are stored here.

THE ONE THING THAT WOULD BE A LIE, and is therefore absent: there is no stored
credibility score and no stored routing rank. This file writes the ATTESTATION
ROWS that a real system would have written; services/credibility.py derives the
score from them at step 9. If you find a number here that a screen displays
directly, that is a bug.

The reports deliberately arrive in English, Hindi and Hinglish, because the
platform accepts all three and the font stack was chosen to render Devanagari.
"""

from __future__ import annotations

import datetime as dt
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.auth.passwords import hash_password  # noqa: E402
from app.config import Config  # noqa: E402
from geoalchemy2 import WKTElement  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models.accounts import Institution, InstitutionCapability, User  # noqa: E402
from app.models.challenges import Challenge, ChallengeAcceptance  # noqa: E402
from app.models.learning import Reflection  # noqa: E402
from app.models.projects import (  # noqa: E402
    Deliverable, IPDeclaration, Milestone, Outcome, Project, Startup,
)
from app.models.proposals import Offer, Proposal, ProjectMentor, Team, TeamMember  # noqa: E402
from app.models.reports import Cluster, Report, ReportLink  # noqa: E402
from app.models.shared import Attestation, Domain, Evidence, EventLog, Region  # noqa: E402
from app.services.embeddings import embed_documents  # noqa: E402
from seed.load import DEMO_PASSWORD, get_or_create  # noqa: E402

GLB = "GL Bajaj Institute of Technology and Management"
GAL = "Galgotias College of Engineering and Technology"
GBU = "Gautam Buddha University"
SHA = "Sharda University"

TODAY = dt.datetime.now(dt.timezone.utc)


def days_ago(n: int) -> dt.datetime:
    return TODAY - dt.timedelta(days=n)


# ── The six reports. Six weeks, one school, one wall. ────────────────────────
#
# The FIFTH is marked repaired. The SIXTH arrives after that repair, and that is
# the whole point: a systemic fault is a fault that survives its own repair. One
# crack is maintenance; a crack that comes back is a question nobody has answered.
#
# PROMOTION_MIN_REPORTS is 6, so the sixth is what fires promotion — live, on
# stage, rather than before the demo begins.
# WHERE THE SCHOOL IS, for the six reports below.
#
# HAND-AUTHORED SEED DATA, on the same footing as the report text itself, which
# is also authored. Knowledge Park, Greater Noida is a real place; the school is
# not named and no real school is identified, because the reports are written
# rather than collected. Authored DATA is legitimate (decision 38); a fabricated
# COMPUTATION is not — and every distance shown on screen is computed by PostGIS
# from these points, never typed.
#
# The six sit within about 40 metres of each other because they describe ONE
# wall, reported by six different people whose phones would each read slightly
# differently. That spread is what makes the duplicate check say "almost the
# same spot" rather than a round number.
SCHOOL_LAT, SCHOOL_LNG = 28.47410, 77.50285

REPORTS = [
    (42, "citizen@demo.local", "en", None,
     "There is a long crack above the door of the Class 5 room at the government "
     "primary school in Knowledge Park. It runs from the door frame up to the ceiling."),
    (38, "parent2@demo.local", "hi", None,
     "स्कूल की दीवार में दरार है और वह हर हफ़्ते बढ़ रही है। बच्चे उसी कमरे में बैठते हैं। "
     "कृपया जल्दी देखिए।"),
    (31, "teacher@demo.local", "en", None,
     "I teach in that room. The crack has widened since the rain last week and small "
     "pieces of plaster are falling on the desks. I have moved the children to the back."),
    (24, "ward@demo.local", "en", None,
     "Ward office note. Inspected the primary school building on request from parents. "
     "Diagonal cracking on the north wall of two classrooms, and the floor of the "
     "verandah has settled by roughly two inches. Requesting technical assessment."),
    (16, "parent2@demo.local", "hinglish", 9,
     "Crack ko plaster karke band kar diya hai. Abhi theek lag raha hai lekin "
     "andar se awaaz aati hai jab upar wale room mein chalte hain."),
    (0, "citizen@demo.local", "hinglish", None,
     "Wahi crack phir se aa gaya hai, plaster ke upar se. Repair ko sirf ek mahina hua "
     "tha. Ab dusri deewar mein bhi patli line dikh rahi hai."),
]

EXTRA_PEOPLE = [
    ("parent2@demo.local", "Sunita Yadav", "citizen"),
    ("teacher@demo.local", "R. Prakash (teacher)", "citizen"),
]

DRAFT_STATEMENT = (
    "Repeated structural cracking at the government primary school in Knowledge Park, "
    "recurring within one month of repair.\n\n"
    "Six reports over six weeks describe diagonal cracking on the north wall of two "
    "classrooms and settlement of the verandah floor. The wall was plastered and closed "
    "in week four; the crack reappeared through the repair in week six, and a second "
    "wall has begun to show the same pattern.\n\n"
    "Because the fault survived its own repair, the cause is unlikely to be the plaster. "
    "What is needed is an assessment of the structure and its foundation — soil "
    "conditions, settlement, concrete quality — and a recommendation on whether the "
    "building can be repaired or must be rebuilt."
)

# Three colleges, three genuinely different disciplinary approaches to one problem.
# All three are defensible from departments each institution actually has.
PROPOSALS = [
    (GLB, 6,
     "Material and load assessment of the school structure",
     "We propose testing what the building is actually made of before deciding what to "
     "do with it. Rebound hammer survey across both affected walls, core sampling for "
     "concrete strength, reinforcement scanning, and a load assessment of the two "
     "classrooms. Our Materials Science and Measurement and Metrology laboratories "
     "cover the testing; the structural interpretation is supervised by the Civil "
     "Engineering department.",
     "We have no way to test the soil beneath the foundation, and no access to a "
     "calibrated concrete core drill. Both would have to come from outside."),
    (GAL, 4,
     "Foundation settlement study of the school building",
     "The verandah has settled and the cracking is diagonal, which points below ground "
     "rather than at the wall. We propose a soil investigation — boreholes at four "
     "corners, plate load testing, and moisture profiling through the monsoon — to "
     "establish whether differential settlement explains the pattern and whether it is "
     "still moving.",
     "We can take the samples but have no field drilling rig, and no way to monitor "
     "movement continuously over the monsoon."),
    (GBU, 2,
     "Survey and monitoring of structural movement",
     "Before repairing again, we propose measuring whether the building is still moving. "
     "Drone photogrammetry to build a dimensional model of the structure, crack width "
     "gauges read fortnightly, and levelling of the verandah floor against a fixed "
     "benchmark. If the movement has stopped, repair is viable; if it has not, it is not.",
     "We need somewhere to store and process large survey datasets, and we have no "
     "budget for the crack gauges."),
]

MILESTONES = [
    ("Site visit and measured survey of both classrooms", 14),
    ("Soil investigation and laboratory testing complete", 45),
    ("Structural analysis and interpretation of results", 75),
    ("Draft findings reviewed with the block education office", 95),
    ("Repair-or-rebuild recommendation submitted", 120),
]

REFLECTIONS = [
    ("proposal",
     "We do not yet know whether the movement has stopped. Everything we plan to "
     "recommend depends on that, and we have no way to measure it until the gauges "
     "are in place."),
]


def person(email: str) -> User:
    return db.session.query(User).filter_by(email=email).one()


def seed_people() -> int:
    """The extra reporters, and enough students to form real multidisciplinary teams."""
    gbn = db.session.query(Region).filter_by(
        name="Gautam Buddha Nagar", level="district").one()
    password = hash_password(DEMO_PASSWORD)
    made = 0

    for email, name, role in EXTRA_PEOPLE:
        _, created = get_or_create(
            User,
            {"role": role, "password_hash": password, "display_name": name,
             "region_id": gbn.id, "organisation_type": "citizen"},
            email=email,
        )
        made += created

    # Three students per proposing institution, each attached to a different
    # capability row — a team across two or more departments is a requirement,
    # not a nicety, so the seed has to be able to satisfy it honestly.
    for institution_name, _, _, _, _ in PROPOSALS:
        institution = db.session.query(Institution).filter_by(name=institution_name).one()
        for n, cap in enumerate(team_capabilities(institution), start=1):
            # update= on display_name: the discipline is IN the name, so a
            # change to team_capabilities() must reach the existing rows.
            # Without it a re-seed prints success and leaves students named
            # after departments they are no longer on.
            _, created = get_or_create(
                User,
                {"role": "student", "password_hash": password,
                 "display_name": f"Student {n}, {cap.name}",
                 "institution_id": institution.id, "region_id": gbn.id},
                update=("display_name",),
                email=f"student{n}.i{institution.id}@demo.local",
            )
            made += created

    db.session.commit()
    return made


def team_capabilities(institution) -> list:
    """The three disciplines a team is drawn from. ONE definition, two callers.

    seed_people() names the students after these and seed_proposals() records
    them on the team, so a single source stops the two drifting — which is
    exactly how every member came to be recorded as Civil Engineering while the
    student names said otherwise.

    TWO RULES, both there to make the team credible rather than merely varied:

    · ONE ROW PER FAMILY. "Computer Science and Engineering", "... (AI)" and
      "... (AIML)" are three rows and one discipline. Taking the first three by
      id gave GL Bajaj a team of three computer-science students for a
      STRUCTURAL SAFETY challenge — distinct in the database, indefensible on
      screen. The family is the name before any bracket.
    · CIVIL ENGINEERING LEADS WHERE IT EXISTS, because the seeded challenge is a
      cracked school building — and the test is the exact department name, not
      the word "Civil". `"Civil" in name` put GBU's SCHOOL OF BUDDHIST STUDIES
      AND CIVILIZATION on a structural-engineering team: the very
      keyword-versus-semantics false positive CLAUDE.md keeps as Q&A ammunition,
      reproduced here by writing the naive test.
    · A DEPARTMENT BEATS A SCHOOL. Departments are the teaching units a team is
      actually drawn from; a school-level row is a whole faculty and says much
      less about who is in the room.
    """
    rows = (
        db.session.query(InstitutionCapability)
        .filter_by(institution_id=institution.id)
        .filter(InstitutionCapability.capability_text != "")
        .order_by(InstitutionCapability.id)
        .all()
    )
    seen, families = set(), []
    for row in rows:
        family = row.name.split("(")[0].strip()
        if family in seen:
            continue
        seen.add(family)
        families.append(row)
    families.sort(key=lambda r: (
        0 if r.name.strip().lower().startswith("civil engineering") else 1,
        0 if (r.level or "").strip() == "department" else 1,
        r.id,
    ))
    return families[:3]


def seed_reports() -> tuple[int, int]:
    """The six reports, their corroboration links, and the trust rows behind them."""
    ward = db.session.query(Region).filter_by(
        name="Knowledge Park", level="block").one()
    education = db.session.query(Domain).filter_by(code="education").one()

    get_or_create(Cluster, {}, region_id=ward.id, domain_id=education.id)
    db.session.commit()
    # get_or_create returns None on insert (it adds without flushing), so the
    # row is re-read rather than assumed.
    cluster = db.session.query(Cluster).filter_by(
        region_id=ward.id, domain_id=education.id).one()

    made = 0
    rows: list[Report] = []
    for index, (age, email, language, resolved_after, text) in enumerate(REPORTS):
        reporter = person(email)
        # Keyed on the TEXT, not on created_at. days_ago() is relative to now,
        # so a timestamp key never matches on a re-run and every run duplicated
        # all six reports. raw_text is write-once and unique per report, which
        # makes it the honest natural key here.
        point = WKTElement(
            f"POINT({SCHOOL_LNG + 0.00008 * (index % 3 - 1):.6f} "
            f"{SCHOOL_LAT + 0.00007 * (index % 4 - 1):.6f})",
            srid=4326,
        )
        existing = db.session.query(Report).filter_by(raw_text=text).one_or_none()
        if existing is None:
            report = Report(
                reporter_id=reporter.id, region_id=ward.id, domain_id=education.id,
                raw_text=text, language=language, status="clustered",
                cluster_id=cluster.id, created_at=days_ago(age),
                # A few metres apart, deterministically — no randomness, so a
                # re-seed on another machine puts them in the same places and
                # any distance on screen is reproducible.
                location=point,
                # Set only on the fifth: the block office closed it. The sixth
                # report arriving after this is the recurrence signal.
                resolved_at=days_ago(age - resolved_after) if resolved_after else None,
            )
            db.session.add(report)
            made += 1
            rows.append(report)
        else:
            # BACKFILL, and it needs to exist for the reason the step 7-8 review
            # found: this branch runs on every re-seed, so a field added to
            # REPORTS after the rows were written would be silently ignored and
            # the seeder would still print success. Only fills what is empty —
            # it never overwrites a point that is already there.
            if existing.location is None:
                existing.location = point
            rows.append(existing)
    db.session.commit()

    # Every later report corroborates the first: this is what the new reporter
    # was shown and said yes to, never something the system decided alone.
    links = 0
    for report in rows[1:]:
        _, created = get_or_create(
            ReportLink, {"kind": "corroborates"},
            report_id=report.id, matched_report_id=rows[0].id,
        )
        links += created

    # Photographs on three of them. Paths only — the files are not in the repo.
    for report in (rows[0], rows[2], rows[5]):
        get_or_create(
            Evidence, {"kind": "photo", "path": f"uploads/seed/crack-{report.id}.jpg"},
            subject_type="report", subject_id=report.id,
        )

    # THE TRUST ROWS. The score is NOT stored — services/credibility.py derives it
    # from exactly these. The AI content check is written with value=None, which
    # is what makes "not evaluated for this domain" a real state rather than a
    # missing row.
    officer = person("officer@demo.local")
    trust = [
        ("cluster_size", 1.0, None, "Six reports of the same wall within six weeks."),
        ("submitter_channel", 1.0, None,
         "One report filed by the ward office, which carries a higher trust weight "
         "than a citizen account."),
        ("evidence", 1.0, None, "Three photographs attached."),
        ("community", 1.0, None, "Five reporters confirmed this was the same problem."),
        ("officer", 1.0, officer.id, "Inspected and confirmed by the district officer."),
        # value=None ON PURPOSE. Decision 25: the spam classifier was trained on
        # Delhi civic-infrastructure text and has never been evaluated on
        # education-domain reports. Abstaining is honest; a confident label from
        # a distribution it has never seen is not.
        ("ai_content_check", None, None,
         "Not evaluated for this domain. The available classifier was trained on "
         "civic infrastructure text and has not been evaluated on school buildings."),
    ]
    for kind, value, actor, note in trust:
        get_or_create(
            Attestation, {"value": value, "note": note, "actor_id": actor},
            subject_type="cluster", subject_id=cluster.id, source_kind=kind,
        )

    db.session.commit()
    return made, links


def seed_challenge() -> Challenge:
    ward = db.session.query(Region).filter_by(
        name="Knowledge Park", level="block").one()
    education = db.session.query(Domain).filter_by(code="education").one()
    cluster = db.session.query(Cluster).filter_by(
        region_id=ward.id, domain_id=education.id).one()

    challenge, _ = get_or_create(
        Challenge,
        {
            "cluster_id": cluster.id, "domain_id": education.id, "region_id": ward.id,
            # Labelled DRAFT. The wording is generated on promotion and is
            # human-editable; nothing about it is a finding.
            "is_draft": True,
            # Open to every institution immediately (decision 46). There is no
            # window and no exclusivity.
            "visibility_state": "open",
            "created_at": days_ago(0),
        },
        statement=DRAFT_STATEMENT,
    )
    db.session.commit()
    return db.session.query(Challenge).filter_by(statement=DRAFT_STATEMENT).one()


def seed_proposals(challenge: Challenge) -> tuple[int, int]:
    """Three proposals, three teams, and one industry offer on a declared gap."""
    proposals = teams = 0
    for institution_name, submitted_days_ago, title, body, gaps in PROPOSALS:
        institution = db.session.query(Institution).filter_by(name=institution_name).one()
        admin = db.session.query(User).filter_by(
            role="university_admin", institution_id=institution.id).one()
        faculty = db.session.query(User).filter_by(
            role="faculty", institution_id=institution.id).one()
        civil = (
            db.session.query(InstitutionCapability)
            .filter_by(institution_id=institution.id, name="Civil Engineering")
            .one_or_none()
        )

        # Acceptance is non-exclusive: all three colleges proceed in parallel.
        get_or_create(
            ChallengeAcceptance,
            {"state": "assigned", "accepted_by": admin.id,
             "department_capability_id": civil.id if civil else None,
             "faculty_mentor_id": faculty.id},
            challenge_id=challenge.id, institution_id=institution.id,
        )

        proposal, created = get_or_create(
            Proposal,
            {"body": body, "declared_gaps": gaps,
             "submitted_at": days_ago(submitted_days_ago)},
            challenge_id=challenge.id, institution_id=institution.id, title=title,
        )
        proposals += created
        db.session.commit()
        proposal = db.session.query(Proposal).filter_by(
            challenge_id=challenge.id, institution_id=institution.id).one()

        team, created = get_or_create(Team, {}, proposal_id=proposal.id)
        teams += created
        db.session.commit()
        team = db.session.query(Team).filter_by(proposal_id=proposal.id).one()

        # EACH STUDENT KEEPS THEIR OWN DISCIPLINE, and the same three rows
        # seed_people() named them after are re-derived here so the two cannot
        # drift. Previously every member was written with the Civil Engineering
        # capability, so all four institutions' teams read as ONE discipline —
        # and PS component 3 requires "multidisciplinary project teams" while
        # screen 8 is defined as a team across two or more departments. The
        # seed could not demonstrate a mandatory component; nothing errored,
        # the factual strip just said the same word three times.
        for n, cap in enumerate(team_capabilities(institution), start=1):
            # By EMAIL, not "every student at this institution": seed/load.py
            # also creates a generic student.i<id>@demo.local account for
            # signing in, and sweeping it in gave every team a fourth member
            # with no discipline of their own.
            student = db.session.query(User).filter_by(
                email=f"student{n}.i{institution.id}@demo.local"
            ).one_or_none()
            if student is None:
                continue
            get_or_create(
                TeamMember, {"capability_id": cap.id},
                team_id=team.id, user_id=student.id,
            )
    db.session.commit()
    return proposals, teams


def seed_offer_project(challenge: Challenge) -> None:
    """A partner answers a DECLARED GAP — not the challenge's domain (decision 8).

    GL Bajaj said it has no concrete core drill and no soil testing. The matching
    engine's second consumer ranks partners against that sentence, and Concrete
    Test House is what it finds. Nothing binds until the university accepts, and
    the partner sees the team by discipline, never by name.
    """
    from app.models.accounts import Partner

    glb = db.session.query(Institution).filter_by(name=GLB).one()
    proposal = db.session.query(Proposal).filter_by(
        challenge_id=challenge.id, institution_id=glb.id).one()
    partner = db.session.query(Partner).filter_by(name="Concrete Test House, Noida").one()

    get_or_create(
        Offer,
        {"partner_id": partner.id, "direction": "partner_offered", "state": "accepted",
         "what_offered": "Concrete core testing, rebound hammer survey and "
                         "reinforcement scanning at our Noida laboratory, plus one "
                         "technician on site for the sampling visit."},
        subject_type="proposal", subject_id=proposal.id,
    )
    db.session.commit()

    project, _ = get_or_create(Project, {"status": "active"}, proposal_id=proposal.id)
    db.session.commit()
    project = db.session.query(Project).filter_by(proposal_id=proposal.id).one()

    # BACKFILL, FOUND BUILDING SCREEN 14: this seeder creates the Project
    # directly rather than through university.team_confirm(), which is where a
    # live team writes this row — so the seeded project had NO faculty mentor,
    # and ProjectMentor's own docstring says one "always exists". The Learning
    # Ledger (decision 21) reads this table; without it, the seeded project's
    # ledger would have nobody to attest.
    faculty = db.session.query(User).filter_by(
        role="faculty", institution_id=glb.id).one()
    get_or_create(
        ProjectMentor, {"user_id": faculty.id},
        project_id=project.id, mentor_kind="faculty",
    )
    db.session.commit()

    for seq, (title, due_in) in enumerate(MILESTONES, start=1):
        get_or_create(
            Milestone,
            {"title": title, "status": "pending",
             "due_date": (TODAY + dt.timedelta(days=due_in)).date()},
            project_id=project.id, seq=seq,
        )

    # An outcome is NOT written. Outcomes default to awaiting_data and stay there
    # until real evidence arrives — a project this young having no outcome is
    # correct, not missing.
    db.session.commit()


def embed_reports() -> int:
    """Embed the reports so the duplicate check has something to compare against.

    WITHOUT THIS THE CHECK CANNOT FIRE AT ALL, and it fails silently: near_match
    skips a report with no embedding, finds nothing, and the reporter is sent
    straight to their report as though nothing similar existed. Found by running
    slice 1 — the seeder wrote six reports about one wall and embedded none of
    them, so demo beat 2 could never have happened.

    search_document on BOTH sides, because report-against-report is a symmetric
    comparison of like with like. That is not the query->document retrieval the
    asymmetry rule governs; the reasoning is written out in citizen/routes.py.

    Only rows that need it, so a re-run costs no Cohere quota.
    """
    pending = (
        db.session.query(Report)
        .filter(Report.embedding.is_(None))
        .order_by(Report.id)
        .all()
    )
    if not pending:
        return 0
    vectors = embed_documents([r.raw_text for r in pending], Config.COHERE_API_KEY)
    for report, vector in zip(pending, vectors):
        report.embedding = vector
    db.session.commit()
    return len(pending)


def embed_challenges() -> int:
    """Routing compares a challenge against capability profiles, so the
    challenge is the QUERY side. Without this, rank_institutions() returns []."""
    from app.models.challenges import Challenge as _C
    from app.services.embeddings import embed_query
    pending = db.session.query(_C).filter(_C.embedding.is_(None)).all()
    for challenge in pending:
        challenge.embedding = embed_query(challenge.statement, Config.COHERE_API_KEY)
    db.session.commit()
    return len(pending)


def embed_proposal_gaps() -> int:
    """gaps.py (services/, the engine's SECOND consumer) compares a proposal's
    declared gaps against partner profiles, so the gaps text is the QUERY side —
    same reasoning as embed_challenges() above, same missing-embedding failure
    if this is skipped: screen 12 would rank nobody for any of the three seeded
    proposals, and nothing would error to say why."""
    from app.services.embeddings import embed_query
    pending = (
        db.session.query(Proposal)
        .filter(Proposal.embedding.is_(None), Proposal.declared_gaps.isnot(None))
        .all()
    )
    for row in pending:
        row.embedding = embed_query(row.declared_gaps, Config.COHERE_API_KEY)
    db.session.commit()
    return len(pending)


# ════════════════════════════════════════════════════════════════════════════
# MORE OF THE DEMO STORY. seed-plan-v2's three challenges, plus a completed
# project and an unclaimed one (decision 27) so the government dashboard reads
# as rigour rather than as an empty platform.
#
# Every report, statement and reflection here is AUTHORED, on the same footing
# as the six school reports above. Nothing derived is stored: no credibility
# score, no routing rank. The one exception the invariants allow is Project B's
# Outcome, which is `verified` because a completed historical project genuinely
# has before-and-after evidence — and that evidence is written into the row.
# ════════════════════════════════════════════════════════════════════════════

CITIZENS = [
    ("resident1@demo.local", "Imran Ali"),
    ("resident2@demo.local", "Kavita Sharma"),
    ("resident3@demo.local", "Ramesh Chand"),
    ("resident4@demo.local", "Farah Naaz"),
    ("resident5@demo.local", "Devendra Singh"),
    ("resident6@demo.local", "Anjali Verma"),
    ("resident7@demo.local", "Mohan Lal"),
    ("resident8@demo.local", "Shabana Khatoon"),
]


def _region(name: str, level: str) -> Region:
    return db.session.query(Region).filter_by(name=name, level=level).one()


def _domain(code: str) -> Domain:
    return db.session.query(Domain).filter_by(code=code).one()


def _cluster(block: Region, domain: Domain) -> Cluster:
    get_or_create(Cluster, {}, region_id=block.id, domain_id=domain.id)
    db.session.commit()
    return db.session.query(Cluster).filter_by(
        region_id=block.id, domain_id=domain.id).one()


def _add_reports(cluster, domain, block, specs, lat, lng, *, cluster_status="clustered"):
    """specs: list of (age_days, email, language, resolved_after_days | None, text).
    Deterministic coordinates a few metres apart. Keyed on raw_text (write-once)."""
    made = 0
    rows = []
    for i, (age, email, lang, resolved_after, text) in enumerate(specs):
        reporter = person(email)
        point = WKTElement(
            f"POINT({lng + 0.00009 * (i % 3 - 1):.6f} {lat + 0.00008 * (i % 4 - 1):.6f})",
            srid=4326,
        )
        row = db.session.query(Report).filter_by(raw_text=text).one_or_none()
        if row is None:
            row = Report(
                reporter_id=reporter.id, region_id=block.id, domain_id=domain.id,
                raw_text=text, language=lang, status=cluster_status,
                cluster_id=cluster.id, created_at=days_ago(age), location=point,
                resolved_at=days_ago(age - resolved_after) if resolved_after else None,
            )
            db.session.add(row)
            made += 1
        elif row.location is None:
            row.location = point
        rows.append(row)
    db.session.commit()
    # Later reports corroborate the first — what each new reporter said yes to.
    for row in rows[1:]:
        get_or_create(ReportLink, {"kind": "corroborates"},
                      report_id=row.id, matched_report_id=rows[0].id)
    db.session.commit()
    return made, rows


def _seeded_challenge(cluster, domain, block, statement, *, is_draft, age_days=0):
    challenge, _ = get_or_create(
        Challenge,
        {"cluster_id": cluster.id, "domain_id": domain.id, "region_id": block.id,
         "is_draft": is_draft, "visibility_state": "open",
         "created_at": days_ago(age_days)},
        statement=statement,
    )
    db.session.commit()
    return db.session.query(Challenge).filter_by(statement=statement).one()


def _extra_students(institution: Institution, n: int = 3) -> list[User]:
    """n students at `institution`, each on a different discipline, so a team
    across two or more departments can be formed honestly."""
    password = hash_password(DEMO_PASSWORD)
    gbn = _region("Gautam Buddha Nagar", "district")
    caps = team_capabilities(institution)[:n]
    out = []
    for k, cap in enumerate(caps, start=1):
        _, _ = get_or_create(
            User,
            {"role": "student", "password_hash": password,
             "display_name": f"Student {k}, {cap.name}",
             "institution_id": institution.id, "region_id": gbn.id},
            update=("display_name",),
            email=f"student{k}.i{institution.id}@demo.local",
        )
        out.append(db.session.query(User).filter_by(
            email=f"student{k}.i{institution.id}@demo.local").one())
    db.session.commit()
    return list(zip(out, caps))


def seed_more_people() -> int:
    made = 0
    gbn = _region("Gautam Buddha Nagar", "district")
    password = hash_password(DEMO_PASSWORD)
    for email, name in CITIZENS:
        _, created = get_or_create(
            User,
            {"role": "citizen", "password_hash": password, "display_name": name,
             "region_id": gbn.id, "organisation_type": "citizen"},
            email=email,
        )
        made += created
    db.session.commit()
    return made


# ── Challenge 2 · flood early warning. FIVE reports, NO challenge. ────────────
# The live-promotion prop (decision: seed at 5, the sixth report submitted on
# stage fires promotion — density hits 6 AND it arrives after report 5's repair
# was logged, so recurrence fires too).
FLOOD_LAT, FLOOD_LNG = 28.55290, 77.55210
FLOOD_REPORTS = [
    (74, "resident1@demo.local", "en", None,
     "The colony behind the Dadri bypass floods every monsoon. Water enters the "
     "ground-floor houses and stays for days. We are never warned in time to move."),
    (61, "resident2@demo.local", "hi", None,
     "बरसात में हमारी गली में घुटनों तक पानी भर जाता है। नाली जाम है और पानी घरों में "
     "घुस आता है। बुज़ुर्गों और बच्चों को निकालने में देर हो जाती है।"),
    (52, "ward@demo.local", "en", None,
     "Ward office note. Low-lying settlement near the Dadri bypass drain. Repeated "
     "waterlogging up to two feet during heavy rain; families evacuated on foot, late. "
     "Requesting a hazard map and an early-warning arrangement."),
    (40, "resident3@demo.local", "hinglish", None,
     "Har saal wahi problem. Pani nikalne ka koi rasta nahi hai, pump kabhi kabhi aata "
     "hai. Warning system hona chahiye taaki hum time pe nikal sakein."),
    (26, "resident4@demo.local", "en", 16,
     "The municipal team cleared the main drain last week and the standing water has "
     "gone down for now. But the same thing will happen with the next big rain."),
]

# ── Challenge 1 · health screening follow-up. Seeded challenge -> Sharda. ─────
HEALTH_LAT, HEALTH_LNG = 28.12440, 77.55870
HEALTH_REPORTS = [
    (48, "resident5@demo.local", "en", None,
     "A health camp screened people in our village for blood pressure and sugar. Many "
     "were told to visit the hospital but almost nobody went. There was no follow-up."),
    (39, "resident6@demo.local", "hi", None,
     "कैंप में जाँच तो हुई पर उसके बाद किसी ने संपर्क नहीं किया। जिनको आगे इलाज की ज़रूरत "
     "थी उनमें से बहुत कम लोग अस्पताल गए।"),
    (30, "ward@demo.local", "en", None,
     "Ward office note. Community screening camp identified about 60 people needing "
     "further care. On a later check, fewer than a fifth had followed up. There is no "
     "system to trace or remind them."),
    (19, "resident7@demo.local", "hinglish", None,
     "Camp ke baad koi phone ya visit nahi aaya. Log bhool jaate hain ya samajh nahi "
     "paate ki hospital jaana zaroori hai. Reminder ka koi tareeka hona chahiye."),
]
HEALTH_STATEMENT = (
    "People screened at community health camps near Jewar are not returning for "
    "treatment, and there is no mechanism to trace or remind them.\n\n"
    "Four reports over six weeks describe a screening camp identifying dozens of "
    "people who needed hospital follow-up, of whom only a small fraction went. "
    "Community health workers have no list, no reminder process and no way to know "
    "who dropped out or why.\n\n"
    "A student team would need to design a way to trace patients after screening, "
    "understand the reasons people do not follow up, and build a reminder and "
    "follow-up process that community health workers can actually run with the "
    "resources they have."
)
HEALTH_PROPOSAL = (
    SHA, "Post-screening follow-up and reminder workflow for health workers",
    "We propose working with the health workers who run the camps to map the current "
    "process end to end, interview a sample of people who did not follow up, and build "
    "a simple register and reminder workflow — paper-first, with an optional SMS step — "
    "that fits how the workers already move through the village. Piloted over two camp "
    "cycles with before-and-after follow-up rates.",
    "We have no budget for an SMS gateway or for health-worker incentives during the "
    "pilot, and no clinical staff to validate the triage criteria.",
)

# ── Project B · completed, historical. agriculture -> Sharda. ────────────────
FARM_LAT, FARM_LNG = 28.10110, 77.60540
FARM_REPORTS = [
    (255, "resident8@demo.local", "en", None,
     "Our wheat yield has dropped for three seasons running. The tubewell water has "
     "turned brackish and white salt crusts form on the field after irrigation."),
    (243, "resident3@demo.local", "hi", None,
     "खेत की मिट्टी सफ़ेद पड़ने लगी है और फ़सल कमज़ोर है। ट्यूबवेल का पानी खारा लगता है।"),
    (232, "ward@demo.local", "en", None,
     "Ward office note. Several farmers on the eastern fields report falling yield and "
     "visible soil salinity. Suspected irrigation water quality. Requesting testing and "
     "guidance on what can still be grown."),
]
FARM_STATEMENT = (
    "Farmers on the eastern fields near Jewar have seen wheat yields fall for three "
    "seasons, with visible soil salinity and brackish tubewell water.\n\n"
    "A student team would need to test the irrigation water and the soil, establish "
    "whether water quality explains the yield loss, and recommend a management "
    "approach — crop choice, leaching, or an alternative water source."
)
FARM_PROPOSAL = (
    SHA, "Irrigation water quality and soil salinity management for the eastern fields",
    "Water sampling from six tubewells across two seasons, soil salinity profiling at "
    "0-15, 15-30 and 30-60 cm, and a screening trial of three salt-tolerant crop "
    "varieties against the farmers' current wheat. Findings written up as a management "
    "plan the block agriculture office can hand out.",
    "We needed a portable EC and pH field kit and lab time for the ion analysis, and "
    "funding for the trial plot inputs.",
)
FARM_MILESTONES = [
    ("Water and soil sampling across both seasons", -210),
    ("Laboratory analysis and salinity mapping complete", -160),
    ("Salt-tolerant variety screening trial harvested", -95),
    ("Management plan handed to the block agriculture office", -40),
]
FARM_OUTCOME = (
    "Wheat yield on the affected plots had fallen roughly 30% over three seasons; "
    "soil EC on the worst plots measured 4.1 dS/m.",
    "On the four plots that adopted the recommended leaching schedule and switched to "
    "the KRL-210 variety, the following season's yield recovered to within 8% of the "
    "block average, and measured soil EC fell to 2.6 dS/m.",
)
FARM_IP = ("copyright", "filed",
           "Field guide: managing irrigation-induced soil salinity for smallholder wheat",
           "L-1289xx/2026")
FARM_STARTUP = ("Kshaar Agri Advisory (student-led soil and water testing service)",
                "DPIIT/2026/xxxxx")
FARM_REFLECTIONS = {
    "mid_milestone": (
        "Our first assumption was that the problem was the soil. The water tests "
        "changed that — the tubewells in the worst-hit strip were the ones drawing "
        "from the deeper aquifer, and that reframed the whole recommendation."),
    "close": (
        "I can now plan and run a two-season field sampling programme, read an EC and "
        "SAR profile, and explain a salinity management plan to a farmer in terms of "
        "what to do this season rather than in numbers."),
}

# ── Project C · unclaimed. accessibility, nobody has accepted. ───────────────
ACCESS_LAT, ACCESS_LNG = 28.47550, 77.51120
ACCESS_REPORTS = [
    (30, "resident6@demo.local", "en", None,
     "The new block CHC has steps at every entrance and no ramp. My mother uses a "
     "wheelchair and we cannot get her inside without three people lifting her."),
    (24, "resident7@demo.local", "hinglish", None,
     "Hospital ke andar jaane ke liye ramp nahi hai. Buzurg aur wheelchair wale logon "
     "ke liye bahut mushkil hai. Toilet bhi accessible nahi hai."),
    (18, "ward@demo.local", "en", None,
     "Ward office note. The community health centre and the panchayat building are both "
     "without ramps, accessible toilets or handrails. Multiple complaints from families "
     "of elderly and disabled residents."),
]
ACCESS_STATEMENT = (
    "Public buildings in Knowledge Park — the community health centre and the "
    "panchayat office — are not accessible to wheelchair users or people with limited "
    "mobility: no ramps, no accessible toilets, no handrails.\n\n"
    "A student team would need to audit the buildings against the accessibility "
    "standards, and produce costed retrofit drawings the local body can build from."
)


def seed_flood_cluster():
    block = _region("Dadri", "block")
    domain = _domain("environment")
    cluster = _cluster(block, domain)
    made, rows = _add_reports(cluster, domain, block, FLOOD_REPORTS, FLOOD_LAT, FLOOD_LNG)
    # Trust rows so the credibility strip has something real to derive from when
    # the live sixth report lands on this cluster.
    officer = person("officer@demo.local")
    for kind, value, actor, note in [
        ("submitter_channel", 1.0, None, "One report filed by the ward office."),
        ("evidence", 1.0, None, "Photographs of standing water attached."),
        ("community", 1.0, None, "Four residents confirmed the same problem."),
        ("ai_content_check", None, None,
         "Not evaluated for this domain. The available classifier was trained on "
         "civic infrastructure text and has not been evaluated on flood reports."),
    ]:
        get_or_create(Attestation, {"value": value, "note": note, "actor_id": actor},
                      subject_type="cluster", subject_id=cluster.id, source_kind=kind)
    db.session.commit()
    return made


def seed_health():
    block = _region("Jewar", "block")
    domain = _domain("healthcare")
    cluster = _cluster(block, domain)
    made, _ = _add_reports(cluster, domain, block, HEALTH_REPORTS, HEALTH_LAT, HEALTH_LNG)
    challenge = _seeded_challenge(cluster, domain, block, HEALTH_STATEMENT,
                                  is_draft=False, age_days=12)
    inst, title, body, gaps = HEALTH_PROPOSAL
    institution = db.session.query(Institution).filter_by(name=inst).one()
    admin = db.session.query(User).filter_by(
        role="university_admin", institution_id=institution.id).one()
    get_or_create(ChallengeAcceptance,
                  {"state": "accepted", "accepted_by": admin.id},
                  challenge_id=challenge.id, institution_id=institution.id)
    get_or_create(Proposal,
                  {"body": body, "declared_gaps": gaps, "submitted_at": days_ago(4)},
                  challenge_id=challenge.id, institution_id=institution.id, title=title)
    db.session.commit()
    return made


def seed_project_b():
    """A finished project with a verified outcome, a filed IP declaration and a
    startup — the completed row the government dashboard needs (decision 27)."""
    block = _region("Jewar", "block")
    domain = _domain("agriculture")
    cluster = _cluster(block, domain)
    made, _ = _add_reports(cluster, domain, block, FARM_REPORTS, FARM_LAT, FARM_LNG,
                           cluster_status="promoted")
    challenge = _seeded_challenge(cluster, domain, block, FARM_STATEMENT,
                                  is_draft=False, age_days=225)

    inst, title, body, gaps = FARM_PROPOSAL
    institution = db.session.query(Institution).filter_by(name=inst).one()
    admin = db.session.query(User).filter_by(
        role="university_admin", institution_id=institution.id).one()
    faculty = db.session.query(User).filter_by(
        role="faculty", institution_id=institution.id).one()
    students = _extra_students(institution, 3)

    lead_cap = students[0][1]
    get_or_create(
        ChallengeAcceptance,
        {"state": "assigned", "accepted_by": admin.id,
         "department_capability_id": lead_cap.id, "faculty_mentor_id": faculty.id},
        challenge_id=challenge.id, institution_id=institution.id)

    get_or_create(Proposal,
                  {"body": body, "declared_gaps": gaps, "submitted_at": days_ago(220)},
                  challenge_id=challenge.id, institution_id=institution.id, title=title)
    db.session.commit()
    proposal = db.session.query(Proposal).filter_by(
        challenge_id=challenge.id, institution_id=institution.id).one()

    get_or_create(Team, {}, proposal_id=proposal.id)
    db.session.commit()
    team = db.session.query(Team).filter_by(proposal_id=proposal.id).one()
    for student, cap in students:
        get_or_create(TeamMember, {"capability_id": cap.id},
                      team_id=team.id, user_id=student.id)

    get_or_create(Project,
                  {"status": "completed",
                   "selected_for_pilot_at": days_ago(180),
                   "selected_by": person("officer@demo.local").id,
                   "created_at": days_ago(215)},
                  proposal_id=proposal.id)
    db.session.commit()
    project = db.session.query(Project).filter_by(proposal_id=proposal.id).one()

    get_or_create(ProjectMentor, {"user_id": faculty.id},
                  project_id=project.id, mentor_kind="faculty")

    for seq, (mtitle, due_offset) in enumerate(FARM_MILESTONES, start=1):
        get_or_create(
            Milestone,
            {"title": mtitle, "status": "done",
             "due_date": (TODAY + dt.timedelta(days=due_offset)).date()},
            project_id=project.id, seq=seq)

    get_or_create(Deliverable,
                  {"kind": "test_result",
                   "title": "Water and soil analysis report, both seasons"},
                  project_id=project.id, milestone_id=None)
    get_or_create(Deliverable,
                  {"kind": "document",
                   "title": "Salinity management plan for the eastern fields"},
                  project_id=project.id, milestone_id=None)

    before, after = FARM_OUTCOME
    get_or_create(Outcome,
                  {"before_indicator": before, "after_indicator": after,
                   "status": "verified", "verified_at": days_ago(30)},
                  project_id=project.id)

    ip_kind, ip_status, ip_title, ip_ref = FARM_IP
    get_or_create(IPDeclaration,
                  {"status": ip_status, "title": ip_title,
                   "filed_by": faculty.id, "reference": ip_ref},
                  project_id=project.id, kind=ip_kind)

    su_name, su_ref = FARM_STARTUP
    get_or_create(Startup,
                  {"registered_on": days_ago(60).date(), "reference": su_ref},
                  project_id=project.id, name=su_name)

    # Mentor attestations and close reflections — the Learning Ledger reads both.
    for student, _cap in students:
        get_or_create(
            Attestation,
            {"value": 1.0, "actor_id": faculty.id,
             "note": "Ran the field sampling programme reliably and interpreted the "
                     "salinity data with growing independence over the project."},
            subject_type="team_member",
            subject_id=db.session.query(TeamMember).filter_by(
                team_id=team.id, user_id=student.id).one().id,
            source_kind="mentor")
        for kind, text in FARM_REFLECTIONS.items():
            get_or_create(Reflection, {"text": text},
                          user_id=student.id, project_id=project.id, prompt_kind=kind)
    db.session.commit()
    return made


def seed_project_c():
    block = _region("Knowledge Park", "block")
    domain = _domain("accessibility")
    cluster = _cluster(block, domain)
    made, _ = _add_reports(cluster, domain, block, ACCESS_REPORTS, ACCESS_LAT, ACCESS_LNG,
                           cluster_status="promoted")
    _seeded_challenge(cluster, domain, block, ACCESS_STATEMENT, is_draft=True, age_days=25)
    db.session.commit()
    return made


def seed_losing_team_ledgers(school_challenge: Challenge) -> int:
    """decision 24: the teams NOT selected for the pilot have Learning Ledgers
    too — that turns "three proposals, one deployment, isn't that waste?" from a
    verbal defence into a screen. GL Bajaj's team already has a project; give the
    other two one so their students' ledgers render."""
    made = 0
    for institution_name in (GAL, GBU):
        institution = db.session.query(Institution).filter_by(name=institution_name).one()
        proposal = db.session.query(Proposal).filter_by(
            challenge_id=school_challenge.id, institution_id=institution.id).one_or_none()
        if proposal is None:
            continue
        faculty = db.session.query(User).filter_by(
            role="faculty", institution_id=institution.id).one()
        get_or_create(Project, {"status": "active"}, proposal_id=proposal.id)
        db.session.commit()
        project = db.session.query(Project).filter_by(proposal_id=proposal.id).one()
        get_or_create(ProjectMentor, {"user_id": faculty.id},
                      project_id=project.id, mentor_kind="faculty")
        for seq, (title, due_in) in enumerate(MILESTONES[:4], start=1):
            get_or_create(
                Milestone,
                {"title": title, "status": "pending",
                 "due_date": (TODAY + dt.timedelta(days=due_in)).date()},
                project_id=project.id, seq=seq)
        team = db.session.query(Team).filter_by(proposal_id=proposal.id).one()
        for tm in db.session.query(TeamMember).filter_by(team_id=team.id).all():
            _, created = get_or_create(
                Reflection,
                {"text": "We do not yet know whether the ground under the building "
                         "has stopped moving. Our whole recommendation depends on "
                         "measuring that first."},
                user_id=tm.user_id, project_id=project.id, prompt_kind="proposal")
            made += created
        db.session.commit()
    return made


def reset_flood_cluster() -> None:
    """Put the flood cluster back to "5 reports, no challenge" so the live
    promotion beat can be run again. Deletes the challenge it raised, any
    reports submitted onto it since, and the notifications that fan-out sent."""
    from app.models.shared import Notification

    block = _region("Dadri", "block")
    domain = _domain("environment")
    cluster = db.session.query(Cluster).filter_by(
        region_id=block.id, domain_id=domain.id).one_or_none()
    if cluster is None:
        print("reset flood    no flood cluster yet — nothing to do")
        return

    seeded_texts = {text for *_rest, text in FLOOD_REPORTS}
    challenge = db.session.query(Challenge).filter_by(cluster_id=cluster.id).one_or_none()
    if challenge is not None:
        ev_ids = [e.id for e in db.session.query(EventLog).filter_by(
            subject_type="challenge", subject_id=challenge.id).all()]
        if ev_ids:
            db.session.query(Notification).filter(
                Notification.event_id.in_(ev_ids)).delete(synchronize_session=False)
            db.session.query(EventLog).filter(
                EventLog.id.in_(ev_ids)).delete(synchronize_session=False)
        db.session.delete(challenge)

    member_ids = [r.id for r in db.session.query(Report).filter_by(cluster_id=cluster.id).all()]
    corr_ev = [e.id for e in db.session.query(EventLog).filter(
        EventLog.verb == "report_corroborated",
        EventLog.subject_type == "report",
        EventLog.subject_id.in_(member_ids)).all()]
    if corr_ev:
        db.session.query(Notification).filter(
            Notification.event_id.in_(corr_ev)).delete(synchronize_session=False)
        db.session.query(EventLog).filter(
            EventLog.id.in_(corr_ev)).delete(synchronize_session=False)

    extra = db.session.query(Report).filter(
        Report.cluster_id == cluster.id, Report.raw_text.notin_(seeded_texts)).all()
    for r in extra:
        db.session.query(ReportLink).filter(
            (ReportLink.report_id == r.id) | (ReportLink.matched_report_id == r.id)
        ).delete(synchronize_session=False)
        db.session.delete(r)

    for r in db.session.query(Report).filter_by(cluster_id=cluster.id).all():
        if r.status == "promoted":
            r.status = "clustered"
    db.session.commit()
    print(f"reset flood    challenge removed, {len(extra)} live report(s) removed, "
          "cluster back to 5")


def main() -> int:
    app = create_app()
    with app.app_context():
        if "--reset-live" in sys.argv:
            reset_flood_cluster()
            return 0
        print("people        ", f"{seed_people():>3} new")
        print("more people   ", f"{seed_more_people():>3} new")
        reports, links = seed_reports()
        print("school reports ", f"{reports:>3} new, {links} corroboration links")
        challenge = seed_challenge()
        proposals, teams = seed_proposals(challenge)
        print("school proposals", f"{proposals:>3} new, {teams} teams")
        seed_offer_project(challenge)
        print("losing-team ledgers", f"{seed_losing_team_ledgers(challenge):>2} reflections")

        print("flood reports ", f"{seed_flood_cluster():>3} new  (5 — no challenge; the live 6th promotes it)")
        print("health story  ", f"{seed_health():>3} new reports  (challenge -> Sharda)")
        print("project B     ", f"{seed_project_b():>3} new reports  (completed, verified outcome, IP, startup)")
        print("project C     ", f"{seed_project_c():>3} new reports  (unclaimed challenge)")

        print("reports embedded", f"{embed_reports():>2}")
        print("challenges embedded", f"{embed_challenges():>1}")
        print("proposal gaps embedded", f"{embed_proposal_gaps():>1}")

        print("\nNOT written, deliberately:")
        print("  - no credibility score / routing rank — both derived from the rows above.")
        print("  - the flood cluster has no challenge — promotion creates it live.")
        print("  - Project A's outcome stays awaiting_data; only the completed")
        print("    historical project (B) carries a verified one, with its evidence.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
