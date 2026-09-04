"""Screens 5 through 11 — the challenge board, one challenge, a proposal, a
team, the institution dashboard, the Learning Ledger, and the NBA/IIC report.

Every institution sees every open challenge (decision 46). Ranking changes the
ORDER in a college's own queue and hides nothing from anyone.

SCREENS 7 AND 8 SHARE ONE ORDERING FORCED BY THE SCHEMA, NOT CHOSEN FREELY:
Team.proposal_id is NOT NULL, so a team cannot exist before its proposal does.
Write the proposal (7) -> form the team (8) -> confirming the team creates the
Project and its milestones. That is also when the faculty mentor is recorded
twice, on purpose: ChallengeAcceptance.faculty_mentor_id closes decision 6's
accept -> assign department -> assign mentor pipeline, and the ProjectMentor row
is what the Learning Ledger will read (decision 21) — the two tables serve
different readers and neither substitutes for the other.
"""

from __future__ import annotations

from datetime import date, timedelta

from flask import Blueprint, abort, current_app, redirect, render_template, request, url_for
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .. import notifications, promotion_flow
from ..auth import guards
from ..extensions import db
from ..models.accounts import Institution, InstitutionCapability, User
from ..models.challenges import Challenge, ChallengeAcceptance
from ..models.learning import PROMPT_KINDS, ProgramOutcome, Reflection
from ..models.projects import Deliverable, Milestone, Project
from ..models.proposals import Offer, Proposal, ProjectMentor, Team, TeamMember
from ..models.reports import Report
from ..models.shared import Attestation, Domain, EventLog, Region
from ..services import routing
from ..services.embeddings import EmbeddingError, embed_query

# A generic starting point, editable later on the project screen (not yet
# built — decision 18 calls for "an editable default template", this is the
# default half). Day offsets are from the day the team is confirmed.
DEFAULT_MILESTONES = [
    ("Problem study and requirement gathering", 14),
    ("Design or prototype ready", 45),
    ("Field or user testing", 75),
    ("Final deliverable and report", 110),
]

bp = Blueprint("university", __name__, template_folder="templates")

# Students and faculty read the board; only the admin accepts (decision 6).
bp.before_request(guards.only("student", "faculty", "university_admin"))


@bp.get("/challenges")
def board():
    """Screen 5. Two tabs: ranked for my college, and everything open."""
    suggested = request.args.get("tab", "suggested") == "suggested"
    challenges = db.session.scalars(
        select(Challenge).order_by(Challenge.created_at.desc())
    ).all()
    me = guards.current_user()

    # Always (challenge, match|None) pairs — the template loops, it does not
    # build. Jinja has no list comprehension and the pairing is route work.
    if suggested and me.institution_id:
        my_matches = _my_matches(challenges, me.institution_id)
        rows = [(c, my_matches.get(c.id)) for c in challenges]
        rows.sort(key=lambda pair: -(pair[1].score if pair[1] else -1))
    else:
        rows = [(c, None) for c in challenges]

    # Which challenges this college has already entered a team for — so the
    # board can show an Accept button inline on the ones it has not.
    my_accepted = set()
    if me.institution_id:
        my_accepted = {
            a.challenge_id for a in db.session.scalars(
                select(ChallengeAcceptance).where(
                    ChallengeAcceptance.institution_id == me.institution_id
                )
            ).all()
        }

    from ..models.reports import Report

    insights = {
        "open": sum(1 for c in challenges if c.visibility_state == "open"),
        "matches": len(my_accepted),
        "reports": db.session.scalar(select(db.func.count()).select_from(Report)) or 0,
        "accepted": len(my_accepted),
    }

    try:
        limit = min(max(int(request.args.get("limit", 8)), 8), 200)
    except (TypeError, ValueError):
        limit = 8
    has_more = len(rows) > limit
    rows = rows[:limit]

    return render_template(
        "board.html",
        suggested=suggested,
        rows=rows,
        has_more=has_more,
        next_limit=limit + 8,
        challenges=challenges,
        institution=db.session.get(Institution, me.institution_id) if me.institution_id else None,
        domains={d.id: d for d in db.session.scalars(select(Domain)).all()},
        places={r.id: r for r in db.session.scalars(select(Region)).all()},
        counts=_report_counts(challenges),
        my_accepted=my_accepted,
        insights=insights,
        is_admin=(me.role == "university_admin" and me.institution_id is not None),
    )


@bp.get("/challenge/<int:challenge_id>")
def detail(challenge_id: int):
    """Screen 6. Why it was raised, who it fits, and the proposals side by side."""
    challenge = db.session.get(Challenge, challenge_id)
    if challenge is None:
        abort(404)

    matches = _rank(challenge)
    proposals = db.session.scalars(
        select(Proposal)
        .where(Proposal.challenge_id == challenge.id)
        # SUBMISSION ORDER, NEVER RANKED (Q3). There is no honest way to say
        # which solution is better before it is built, and the label on screen
        # says so.
        .order_by(Proposal.submitted_at, Proposal.id)
    ).all()

    me = guards.current_user()
    institutions = {i.id: i for i in db.session.scalars(select(Institution)).all()}

    # Every university role can see what THEIR college is doing with this
    # challenge and follow it through — only accepting is the admin's alone.
    my_proposal = _proposal_for(challenge.id, me.institution_id)
    my_project = None
    if my_proposal is not None:
        my_project = db.session.scalar(
            select(Project).where(Project.proposal_id == my_proposal.id)
        )
    return render_template(
        "challenge.html",
        challenge=challenge,
        domain=db.session.get(Domain, challenge.domain_id) if challenge.domain_id else None,
        place=db.session.get(Region, challenge.region_id) if challenge.region_id else None,
        matches=matches,
        institutions=institutions,
        tied=routing.tied_leaders(matches),
        report_count=_report_count(challenge),
        proposals=_strip_all(proposals, institutions),
        my_acceptance=_acceptance(challenge.id, me.institution_id),
        my_proposal=my_proposal,
        my_project=my_project,
        can_accept=(me.role == "university_admin" and me.institution_id is not None),
        is_admin=(me.role == "university_admin"),
    )


@bp.post("/challenge/<int:challenge_id>/accept")
@guards.roles_required("university_admin")
def accept(challenge_id: int):
    """One button. Acceptance is NON-EXCLUSIVE — several colleges may each
    field a team (decision 6), so this never closes the challenge."""
    challenge = db.session.get(Challenge, challenge_id)
    me = guards.current_user()
    if challenge is None or me.institution_id is None:
        abort(404)

    if _acceptance(challenge_id, me.institution_id) is None:
        db.session.add(ChallengeAcceptance(
            challenge_id=challenge_id, institution_id=me.institution_id,
            state="accepted", accepted_by=me.id,
        ))
        db.session.add(EventLog(actor_id=me.id, subject_type="challenge",
                                subject_id=challenge_id, verb="accepted"))
        notifications.notify(
            promotion_flow.reporters_of(challenge),
            verb="challenge_accepted", subject_type="challenge",
            subject_id=challenge_id, actor_id=me.id,
        )
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()  # uq_acceptance_pair: a double-click raced us here
    if request.form.get("return_to") == "board":
        return redirect(url_for("university.board"))
    return redirect(url_for("university.detail", challenge_id=challenge_id))


@bp.route("/challenge/<int:challenge_id>/proposal", methods=["GET", "POST"])
def proposal(challenge_id: int):
    """Screen 7. Write, declare gaps, view — one screen, edited in place."""
    challenge = db.session.get(Challenge, challenge_id)
    me = guards.current_user()
    if challenge is None or me.institution_id is None:
        abort(404)
    if _acceptance(challenge_id, me.institution_id) is None:
        # Decision 6: accept, THEN write a proposal. Nowhere to write one yet.
        return redirect(url_for("university.detail", challenge_id=challenge_id))

    existing = _proposal_for(challenge_id, me.institution_id)

    if request.method == "GET":
        return render_template("proposal.html", challenge=challenge, proposal=existing)

    title = (request.form.get("title") or "").strip()
    body = (request.form.get("body") or "").strip()
    gaps = (request.form.get("declared_gaps") or "").strip() or None
    if not title or not body:
        return render_template(
            "proposal.html", challenge=challenge, proposal=existing,
            notice="A title and a description are both needed.",
        ), 400

    # DECLARED-GAPS EMBEDDING, BEST-EFFORT. gaps.py (services/, the engine's
    # second consumer) ranks on a STORED vector, the same way routing.py reads
    # challenge.embedding rather than calling Cohere on every board page load.
    # A Cohere outage must not stop the proposal from saving — the same "every
    # report is accepted" reasoning applied here, so a failure is swallowed and
    # the field stays None, which rank() already treats as "not evaluated".
    gaps_embedding = None
    if gaps:
        try:
            gaps_embedding = embed_query(gaps, current_app.config["COHERE_API_KEY"])
        except EmbeddingError:
            pass

    if existing:
        existing.title, existing.body, existing.declared_gaps = title, body, gaps
        if not gaps:
            existing.embedding = None  # gaps cleared -> nothing left to match on
        elif gaps_embedding is not None:
            existing.embedding = gaps_embedding
        # else: gaps text present but this embed call failed — leave the old
        # vector (stale but present) rather than erase a working match because
        # of one API hiccup on an otherwise-successful edit.
        db.session.commit()
    else:
        existing = Proposal(challenge_id=challenge_id, institution_id=me.institution_id,
                             title=title, body=body, declared_gaps=gaps,
                             embedding=gaps_embedding)
        db.session.add(existing)
        try:
            db.session.flush()
            db.session.add(EventLog(actor_id=me.id, subject_type="proposal",
                                     subject_id=existing.id, verb="submitted"))
            notifications.notify(
                promotion_flow.reporters_of(challenge),
                verb="proposal_submitted", subject_type="challenge",
                subject_id=challenge_id, actor_id=me.id,
            )
            db.session.commit()
        except IntegrityError:
            # uq_proposal_per_institution: a double-click raced us here. The
            # other request's row is the real one — edit that instead of
            # silently discarding this person's just-typed text.
            db.session.rollback()
            return render_template(
                "proposal.html", challenge=challenge,
                proposal=_proposal_for(challenge_id, me.institution_id),
                notice="This proposal was just saved from another tab. Your changes below "
                       "have not been kept — please re-enter them.",
            ), 409
    return redirect(url_for("university.team", challenge_id=challenge_id))


@bp.get("/challenge/<int:challenge_id>/team")
def team(challenge_id: int):
    """Screen 8. Across two or more departments; assigns the faculty mentor."""
    challenge = db.session.get(Challenge, challenge_id)
    me = guards.current_user()
    if challenge is None or me.institution_id is None:
        abort(404)
    proposal_row = _proposal_for(challenge_id, me.institution_id)
    if proposal_row is None:
        return redirect(url_for("university.proposal", challenge_id=challenge_id))
    acceptance = _acceptance(challenge_id, me.institution_id)

    team_row = _team_for(proposal_row.id)
    members = []
    on_team_ids = set()
    if team_row:
        rows = db.session.execute(
            select(TeamMember, User, InstitutionCapability)
            .join(User, User.id == TeamMember.user_id)
            .join(InstitutionCapability, InstitutionCapability.id == TeamMember.capability_id)
            .where(TeamMember.team_id == team_row.id)
        ).all()
        members = [{"user": r[1], "capability": r[2]} for r in rows]
        on_team_ids = {r[1].id for r in rows}

    ready = len({m["capability"].id for m in members}) >= 2
    candidates = [
        u for u in db.session.scalars(
            select(User).where(User.institution_id == me.institution_id,
                                User.role == "student")
        ).all()
        if u.id not in on_team_ids
    ]
    faculty = db.session.scalars(
        select(User).where(User.institution_id == me.institution_id,
                            User.role == "faculty")
    ).all()
    capabilities = db.session.scalars(
        select(InstitutionCapability)
        .where(InstitutionCapability.institution_id == me.institution_id)
        .order_by(InstitutionCapability.name)
    ).all()
    # The "add a member" select offers every department (a new member can come
    # from any of them); the "lead department" select must offer only what the
    # team ACTUALLY has — otherwise a choice outside that set gets silently
    # substituted in team_confirm() with no error shown, and the admin never
    # learns their pick was overridden.
    team_capability_ids = {m["capability"].id for m in members}
    team_capabilities = [c for c in capabilities if c.id in team_capability_ids]

    project = db.session.scalar(select(Project).where(Project.proposal_id == proposal_row.id))

    return render_template(
        "team.html", challenge=challenge, proposal=proposal_row, members=members,
        ready=ready, candidates=candidates, faculty=faculty, capabilities=capabilities,
        team_capabilities=team_capabilities,
        assigned=bool(acceptance and acceptance.state == "assigned"), project=project,
    )


@bp.post("/challenge/<int:challenge_id>/team/add-member")
@guards.roles_required("university_admin")
def team_add_member(challenge_id: int):
    """Team composition is part of decision 6's admin-owned pipeline, same as
    accept() and team_confirm() below — one role runs the whole screen."""
    me = guards.current_user()
    proposal_row = _proposal_for(challenge_id, me.institution_id)
    if proposal_row is None:
        abort(404)

    student = db.session.get(User, request.form.get("user_id", type=int))
    capability = db.session.get(InstitutionCapability, request.form.get("capability_id", type=int))
    if (student is None or student.institution_id != me.institution_id
            or student.role != "student"
            or capability is None or capability.institution_id != me.institution_id):
        abort(400)

    team_row = _team_for(proposal_row.id)
    if team_row is None:
        team_row = Team(proposal_id=proposal_row.id)
        db.session.add(team_row)
        db.session.flush()

    db.session.add(TeamMember(team_id=team_row.id, user_id=student.id,
                               capability_id=capability.id))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()  # uq_team_member: already on this team
    return redirect(url_for("university.team", challenge_id=challenge_id))


@bp.post("/challenge/<int:challenge_id>/team/confirm")
@guards.roles_required("university_admin")
def team_confirm(challenge_id: int):
    """Needs students from >=2 departments (decision 6 / screen 8's own
    definition: "across two or more departments"). Confirming is what starts
    the project — milestones seeded from the default template (decision 18)."""
    me = guards.current_user()
    proposal_row = _proposal_for(challenge_id, me.institution_id)
    acceptance = _acceptance(challenge_id, me.institution_id)
    if proposal_row is None or acceptance is None:
        abort(404)
    if acceptance.state == "assigned":
        # team.html only offers this form while not yet assigned, so a second
        # POST here is a resubmit (back-button, a replay), not a real
        # re-confirm — a no-op protects the mentor/milestones already set
        # rather than silently overwriting institutional accountability.
        return redirect(url_for("university.team", challenge_id=challenge_id))

    team_row = _team_for(proposal_row.id)
    disciplines = set(db.session.scalars(
        select(TeamMember.capability_id).where(TeamMember.team_id == team_row.id)
    ).all()) if team_row else set()
    if len(disciplines) < 2:
        return redirect(url_for("university.team", challenge_id=challenge_id))

    mentor = db.session.get(User, request.form.get("faculty_mentor_id", type=int))
    if mentor is None or mentor.institution_id != me.institution_id or mentor.role != "faculty":
        abort(400)
    lead_capability_id = request.form.get("department_capability_id", type=int)
    if lead_capability_id not in disciplines:
        lead_capability_id = sorted(disciplines)[0]

    acceptance.faculty_mentor_id = mentor.id
    acceptance.department_capability_id = lead_capability_id
    acceptance.state = "assigned"

    project = db.session.scalar(select(Project).where(Project.proposal_id == proposal_row.id))
    if project is None:
        project = Project(proposal_id=proposal_row.id)
        db.session.add(project)
        db.session.flush()
        for seq, (title, days) in enumerate(DEFAULT_MILESTONES, start=1):
            db.session.add(Milestone(project_id=project.id, seq=seq, title=title,
                                      due_date=date.today() + timedelta(days=days)))
        db.session.add(EventLog(actor_id=me.id, subject_type="project",
                                 subject_id=project.id, verb="started"))

    # team.html only renders this form while not yet assigned, so a second
    # confirm with a different mentor is not a real path today — re-confirming
    # gets its own decision when a re-edit surface exists.
    has_faculty_mentor = db.session.scalar(
        select(ProjectMentor.id).where(ProjectMentor.project_id == project.id,
                                        ProjectMentor.mentor_kind == "faculty")
    )
    if has_faculty_mentor is None:
        db.session.add(ProjectMentor(project_id=project.id, mentor_kind="faculty",
                                      user_id=mentor.id))

    db.session.add(EventLog(actor_id=me.id, subject_type="challenge_acceptance",
                             subject_id=acceptance.id, verb="assigned"))
    try:
        db.session.commit()
    except IntegrityError:
        # Project.proposal_id is unique: a double-click raced us here, and the
        # other request's row already started the project. Same race guard
        # every sibling route in this file already carries.
        db.session.rollback()
    return redirect(url_for("university.team", challenge_id=challenge_id))


@bp.get("/dashboard")
def dashboard():
    """Screen 9. Each university role lands on the surface that is theirs:
      university_admin -> every project the college has sent
      faculty          -> the students they mentor, to monitor and attest
      student          -> the project(s) they are on a team for
    """
    me = guards.current_user()
    default_tab = "mentees" if me.role == "faculty" else "projects"
    tab = request.args.get("tab", default_tab)
    if tab == "mentees" and me.role != "faculty":
        tab = "projects"  # only a faculty mentor has mentees

    if tab == "mentees":
        return render_template("dashboard.html", tab=tab, mentees=_mentees_for(me))

    if me.role == "student":
        rows = _student_projects(me)
    elif me.role == "faculty":
        rows = _projects_for_faculty(me)
    else:
        rows = _projects_for(me.institution_id)

    to_accept = 0
    if me.role == "university_admin" and me.institution_id:
        accepted = {
            a.challenge_id for a in db.session.scalars(
                select(ChallengeAcceptance).where(
                    ChallengeAcceptance.institution_id == me.institution_id
                )
            ).all()
        }
        open_ids = {c.id for c in db.session.scalars(
            select(Challenge).where(Challenge.visibility_state == "open")
        ).all()}
        to_accept = len(open_ids - accepted)

    return render_template("dashboard.html", tab=tab, rows=rows, to_accept=to_accept)


@bp.post("/mentee/<int:team_member_id>/attest")
@guards.roles_required("faculty")
def attest_mentee(team_member_id: int):
    """The engine's SECOND attestation consumer (decision 21) — an attestation
    row the Learning Ledger will read, same mechanism as officer/credibility.
    ONCE per mentor per student, like every other attestation source: this is
    a fact log, not an editable field, so an existing attestation is shown,
    never overwritten."""
    me = guards.current_user()
    team_member = db.session.get(TeamMember, team_member_id)
    if team_member is None or not _mentors(me.id, team_member):
        abort(404)
    note = (request.form.get("note") or "").strip()
    if not note:
        return redirect(url_for("university.dashboard", tab="mentees"))
    db.session.add(Attestation(subject_type="team_member", subject_id=team_member_id,
                                source_kind="mentor", value=1.0, note=note, actor_id=me.id))
    notifications.notify(
        {team_member.user_id}, verb="mentor_attested",
        subject_type="user", subject_id=team_member.user_id, actor_id=me.id,
    )
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()  # uq_attestation_once_per_source: already attested
    return redirect(url_for("university.dashboard", tab="mentees"))


@bp.get("/ledger/<int:student_id>")
def ledger(student_id: int):
    """Screen 10. NEVER industry-visible — this blueprint's own guard already
    excludes industry_partner, and that is the whole enforcement; there is no
    separate check to forget. Visible to the student themselves, any faculty
    who mentors one of their projects, or their own institution's admin."""
    me = guards.current_user()
    student = db.session.get(User, student_id)
    if student is None or student.role != "student":
        abort(404)
    if not _may_view_ledger(me, student):
        abort(403)

    entries = _ledgers_for(student)
    program_outcomes = db.session.scalars(
        select(ProgramOutcome).order_by(ProgramOutcome.code)
    ).all()
    return render_template(
        "ledger.html", student=student, entries=entries,
        can_write=(me.id == student.id), prompt_kinds=PROMPT_KINDS,
        program_outcomes=program_outcomes,
    )


@bp.post("/ledger/<int:student_id>/reflection/<int:project_id>")
def write_reflection(student_id: int, project_id: int):
    """Student-authored ONLY (invariant) — captured once, never edited, same
    write-once ethos as a report's raw_text. Only "mid_milestone" and "close":
    the "proposal" prompt IS proposals.declared_gaps, already captured there
    (decision 21) — a separate row for it is not this screen's job."""
    me = guards.current_user()
    if me.id != student_id:
        abort(403)
    # THE ONLY GUARD WAS "posting as yourself" — project_id came straight from
    # the URL with no check the student is actually on that project's team.
    # Inert today (both ledger views join through the real TeamMember row, so
    # an orphaned reflection never renders) but it is still a stray row in a
    # table this codebase calls "human-authored, write-once, never fabricated"
    # — and it starts rendering the moment that student is ever legitimately
    # added to that project, attributing a reflection to work they may not
    # have done.
    on_team = db.session.scalar(
        select(TeamMember.id)
        .join(Team, Team.id == TeamMember.team_id)
        .join(Proposal, Proposal.id == Team.proposal_id)
        .join(Project, Project.proposal_id == Proposal.id)
        .where(TeamMember.user_id == student_id, Project.id == project_id)
    )
    if on_team is None:
        abort(404)
    prompt_kind = request.form.get("prompt_kind")
    text = (request.form.get("text") or "").strip()
    if prompt_kind not in ("mid_milestone", "close") or not text:
        return redirect(url_for("university.ledger", student_id=student_id))
    db.session.add(Reflection(user_id=student_id, project_id=project_id,
                               prompt_kind=prompt_kind, text=text))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()  # uq_reflection: already written for this project
    return redirect(url_for("university.ledger", student_id=student_id))


@bp.get("/accreditation-report")
@guards.roles_required("university_admin")
def accreditation_report():
    """Screen 11. "One button generates the report on screen" (decision 24) —
    generation IS the page render; nothing is stored, so there is nothing a
    POST would do that this GET does not already do. Every project at this
    college, including the ones NOT selected for pilot — decision 24's own
    point: "three proposals, one deployment, isn't that waste?" answered as a
    screen, not a sentence."""
    me = guards.current_user()
    return render_template(
        "report.html",
        institution=db.session.get(Institution, me.institution_id),
        projects=_institution_ledgers(me.institution_id),
    )


# ── helpers ──────────────────────────────────────────────────────────────────

def _proposal_for(challenge_id, institution_id):
    if institution_id is None:
        return None
    return db.session.scalars(
        select(Proposal).where(Proposal.challenge_id == challenge_id,
                                Proposal.institution_id == institution_id)
    ).first()


def _team_for(proposal_id):
    return db.session.scalars(select(Team).where(Team.proposal_id == proposal_id)).first()


def _capability_rows():
    return [
        routing.CapabilityRow(
            id=c.id, institution_id=c.institution_id, name=c.name, level=c.level,
            specialisations=c.specialisations, capability_text=c.capability_text,
            embedding=c.embedding,
        )
        for c in db.session.scalars(select(InstitutionCapability)).all()
    ]


def _rank(challenge, capability_rows=None):
    """NO LIMIT (decision 47) — passing MAX_CANDIDATES would render three of the
    seeded four-way tie and destroy the beat the tie exists to create.

    `capability_rows` may be passed in by a caller ranking several challenges in
    one request, so the table is fetched once rather than once per challenge."""
    return routing.rank_institutions(
        challenge.embedding,
        capability_rows if capability_rows is not None else _capability_rows(),
        high=current_app.config["MATCH_HIGH_THRESHOLD"],
        medium=current_app.config["MATCH_MEDIUM_THRESHOLD"],
    )


def _my_matches(challenges, institution_id) -> dict[int, routing.Match]:
    """One institution's match against every open challenge on the board.

    Builds the Candidate list from capability_rows ONCE and reuses it across
    every challenge, rather than calling routing.rank_institutions() per
    challenge — each call rebuilds the same challenge-independent Candidate
    list from scratch, wasted work that grows with both challenges and
    capability rows. Same fix shape this file has now applied to queries
    (capability rows, report counts, disciplines) — this one is CPU, not a
    round trip, but the redundancy is identical."""
    candidates = routing.candidates_from(_capability_rows())
    high = current_app.config["MATCH_HIGH_THRESHOLD"]
    medium = current_app.config["MATCH_MEDIUM_THRESHOLD"]
    out = {}
    for challenge in challenges:
        for m in routing.rank(challenge.embedding, candidates, high=high, medium=medium):
            if m.group_id == institution_id:
                out[challenge.id] = m
                break
    return out


def _report_count(challenge) -> int:
    if challenge.cluster_id is None:
        return 0
    return db.session.scalar(
        select(func.count()).select_from(Report).where(
            Report.cluster_id == challenge.cluster_id
        )
    ) or 0


def _report_counts(challenges) -> dict[int, int]:
    """The board's version of _report_count: one grouped query for all of them,
    not one query per challenge (the same N+1 shape _capability_rows fixed above)."""
    cluster_ids = [c.cluster_id for c in challenges if c.cluster_id is not None]
    tally = {}
    if cluster_ids:
        tally = dict(db.session.execute(
            select(Report.cluster_id, func.count())
            .where(Report.cluster_id.in_(cluster_ids))
            .group_by(Report.cluster_id)
        ).all())
    return {c.id: tally.get(c.cluster_id, 0) for c in challenges}


def _acceptance(challenge_id, institution_id):
    if institution_id is None:
        return None
    return db.session.scalars(
        select(ChallengeAcceptance).where(
            ChallengeAcceptance.challenge_id == challenge_id,
            ChallengeAcceptance.institution_id == institution_id,
        )
    ).first()


def _strip_all(proposals: list, institutions: dict) -> list[dict]:
    """The factual strip (Q3): every line countable or true, zero adjectives.

    ONE query per fact across every proposal on the challenge, not three
    per proposal — the N+1 shape this file has now fixed three times
    (capability rows, report counts, and here). `institutions` is passed in
    rather than re-fetched: detail() already has the whole table for the
    routing matches loop."""
    if not proposals:
        return []
    ids = [p.id for p in proposals]

    disciplines_by_proposal = {}
    rows = db.session.execute(
        select(Team.proposal_id, InstitutionCapability.name)
        .select_from(Team)
        .join(TeamMember, TeamMember.team_id == Team.id)
        .join(InstitutionCapability, InstitutionCapability.id == TeamMember.capability_id)
        .where(Team.proposal_id.in_(ids))
    ).all()
    for proposal_id, name in rows:
        disciplines_by_proposal.setdefault(proposal_id, set()).add(name)

    offers_by_proposal: dict[int, list] = {pid: [] for pid in ids}
    for offer in db.session.scalars(
        select(Offer).where(Offer.subject_type == "proposal",
                            Offer.subject_id.in_(ids),
                            # declined/withdrawn is not backing any more — showing
                            # it as "covered by a partner" would be exactly the
                            # kind of confident-but-wrong figure the integrity
                            # rule forbids.
                            Offer.state.in_(("open", "accepted")))
    ).all():
        offers_by_proposal[offer.subject_id].append(offer)

    out = []
    for p in proposals:
        disciplines = sorted(disciplines_by_proposal.get(p.id, set()))
        offers = offers_by_proposal[p.id]
        out.append({
            "proposal": p,
            "institution": institutions.get(p.institution_id),
            "disciplines": disciplines,
            "gaps": (p.declared_gaps or "").strip(),
            "offers": offers,
            # Derived, and it may STATE what is there and never evaluate (Q3).
            "summary": _summary(disciplines, p, offers),
        })
    return out


def _summary(disciplines, proposal, offers) -> str:
    """Q3: may STATE what is there, never evaluate.

    "Covered" is claimed only for an ACCEPTED offer. "open" is a request
    nobody has answered yet or a pitch the university hasn't taken up —
    decision 7 says nothing binds until the university accepts, so an open
    offer is not coverage and saying so would be exactly the kind of
    confident-but-wrong claim the integrity rule forbids.
    """
    parts = [f"{len(disciplines)} discipline{'' if len(disciplines) == 1 else 's'}"]
    backed = any(o.state == "accepted" for o in offers)
    if (proposal.declared_gaps or "").strip():
        parts.append("gaps declared" + (", covered by a partner" if backed else ", not yet covered"))
    elif backed:
        parts.append("industry backing offered")
    return ". ".join(parts) + "."


def _project_rows(proposals: list) -> list[dict]:
    """Turn a list of Proposals into dashboard rows, every fact batched.
    Shared by the admin / faculty / student dashboard views."""
    if not proposals:
        return []
    proposal_ids = [p.id for p in proposals]
    challenges = {c.id: c for c in db.session.scalars(select(Challenge)).all()}
    projects = {p.proposal_id: p for p in db.session.scalars(
        select(Project).where(Project.proposal_id.in_(proposal_ids))
    ).all()}
    project_ids = [p.id for p in projects.values()]

    done, total = {}, {}
    for project_id, status in db.session.execute(
        select(Milestone.project_id, Milestone.status).where(Milestone.project_id.in_(project_ids))
    ).all() if project_ids else []:
        total[project_id] = total.get(project_id, 0) + 1
        if status == "done":
            done[project_id] = done.get(project_id, 0) + 1

    rows = []
    for p in proposals:
        project = projects.get(p.id)
        rows.append({
            "proposal": p,
            "challenge": challenges.get(p.challenge_id),
            "project": project,
            "milestones_done": done.get(project.id, 0) if project else 0,
            "milestones_total": total.get(project.id, 0) if project else 0,
        })
    return rows


def _projects_for(institution_id: int | None) -> list[dict]:
    """Admin: every proposal the college has sent."""
    if institution_id is None:
        return []
    return _project_rows(db.session.scalars(
        select(Proposal).where(Proposal.institution_id == institution_id)
    ).all())


def _student_projects(me: User) -> list[dict]:
    """Student: only the project(s) they are on a team for — not the whole
    college's. A student sees what is THEIRS to work on."""
    return _project_rows(db.session.scalars(
        select(Proposal)
        .join(Team, Team.proposal_id == Proposal.id)
        .join(TeamMember, TeamMember.team_id == Team.id)
        .where(TeamMember.user_id == me.id)
    ).all())


def _projects_for_faculty(me: User) -> list[dict]:
    """Faculty (on the 'projects' tab): the projects they mentor."""
    return _project_rows(db.session.scalars(
        select(Proposal)
        .join(Project, Project.proposal_id == Proposal.id)
        .join(ProjectMentor, (ProjectMentor.project_id == Project.id)
              & (ProjectMentor.mentor_kind == "faculty")
              & (ProjectMentor.user_id == me.id))
    ).all())


def _mentees_for(faculty: User) -> list[dict]:
    """Screen 9's "My mentees" tab. ONE query for every mentee across every
    project this faculty mentors, plus one for existing attestations —
    the join does the batching, not a loop per project."""
    rows = db.session.execute(
        select(Project, Proposal, TeamMember, User, InstitutionCapability)
        .select_from(ProjectMentor)
        .join(Project, Project.id == ProjectMentor.project_id)
        .join(Proposal, Proposal.id == Project.proposal_id)
        .join(Team, Team.proposal_id == Proposal.id)
        .join(TeamMember, TeamMember.team_id == Team.id)
        .join(User, User.id == TeamMember.user_id)
        .join(InstitutionCapability, InstitutionCapability.id == TeamMember.capability_id)
        .where(ProjectMentor.user_id == faculty.id, ProjectMentor.mentor_kind == "faculty")
    ).all()
    if not rows:
        return []

    team_member_ids = [r[2].id for r in rows]
    attested = {
        a.subject_id: a
        for a in db.session.scalars(
            select(Attestation).where(
                Attestation.subject_type == "team_member",
                Attestation.subject_id.in_(team_member_ids),
                Attestation.source_kind == "mentor",
                Attestation.actor_id == faculty.id,
            )
        ).all()
    }

    return [
        {
            "project": project, "proposal": proposal, "team_member_id": team_member.id,
            "student": student, "capability": capability,
            "attestation": attested.get(team_member.id),
        }
        for project, proposal, team_member, student, capability in rows
    ]


def _mentors(faculty_id: int, team_member: TeamMember) -> bool:
    """Is this faculty member the mentor of the project this student is on?
    Not just "any faculty at the institution" — the industry invariant's
    reasoning applies here too: an attestation with the wrong actor is a
    fabricated record of who vouched for a student."""
    return db.session.scalar(
        select(ProjectMentor.id)
        .select_from(TeamMember)
        .join(Team, Team.id == TeamMember.team_id)
        .join(Proposal, Proposal.id == Team.proposal_id)
        .join(Project, Project.proposal_id == Proposal.id)
        .join(ProjectMentor, (ProjectMentor.project_id == Project.id)
              & (ProjectMentor.mentor_kind == "faculty")
              & (ProjectMentor.user_id == faculty_id))
        .where(TeamMember.id == team_member.id)
    ) is not None


def _may_view_ledger(me: User, student: User) -> bool:
    """Never industry-visible (invariant) is enforced one level up, by this
    blueprint's own guard — industry_partner never reaches this function."""
    if me.id == student.id:
        return True
    if me.role == "university_admin":
        return me.institution_id == student.institution_id
    if me.role == "faculty":
        team_members = db.session.scalars(
            select(TeamMember).where(TeamMember.user_id == student.id)
        ).all()
        return any(_mentors(me.id, tm) for tm in team_members)
    return False


def _ledgers_for(student: User) -> list[dict]:
    """One ledger entry per project this student is on a team for — a student
    could be on more than one over time, and hiding the others would be a
    silent gap, not a simplification."""
    rows = db.session.execute(
        select(TeamMember, Project, Proposal)
        .join(Team, Team.id == TeamMember.team_id)
        .join(Proposal, Proposal.id == Team.proposal_id)
        .join(Project, Project.proposal_id == Proposal.id)
        .where(TeamMember.user_id == student.id)
    ).all()
    entries = []
    for team_member, project, proposal in rows:
        reflections = {
            r.prompt_kind: r for r in db.session.scalars(
                select(Reflection).where(Reflection.user_id == student.id,
                                          Reflection.project_id == project.id)
            ).all()
        }
        milestones = db.session.scalars(
            select(Milestone).where(Milestone.project_id == project.id)
        ).all()
        entries.append({
            "project": project, "proposal": proposal,
            # "What they came in with" (decision 24) IS the proposal prompt —
            # proposals.declared_gaps, one field, two consumers (decision 21).
            "declared_gaps": (proposal.declared_gaps or "").strip(),
            "reflections": reflections,
            "mentor_attestation": db.session.scalars(
                select(Attestation).where(Attestation.subject_type == "team_member",
                                          Attestation.subject_id == team_member.id,
                                          Attestation.source_kind == "mentor")
            ).first(),
            "deliverables": db.session.scalars(
                select(Deliverable).where(Deliverable.project_id == project.id)
            ).all(),
            "milestones_done": sum(1 for m in milestones if m.status == "done"),
            "milestones_total": len(milestones),
        })
    return entries


def _institution_ledgers(institution_id: int | None) -> list[dict]:
    """Screen 11: every project at this college, every student on each — every
    fact fetched ONCE across all of them, not once per student. Five straight
    slices have re-taught this file the same lesson; not making it a sixth."""
    if institution_id is None:
        return []
    proposals = db.session.scalars(
        select(Proposal).where(Proposal.institution_id == institution_id)
    ).all()
    if not proposals:
        return []
    proposal_ids = [p.id for p in proposals]
    proposal_by_id = {p.id: p for p in proposals}

    projects = db.session.scalars(
        select(Project).where(Project.proposal_id.in_(proposal_ids))
    ).all()
    if not projects:
        return []
    project_ids = [pr.id for pr in projects]
    project_by_proposal_id = {pr.proposal_id: pr for pr in projects}
    challenges = {c.id: c for c in db.session.scalars(select(Challenge)).all()}

    members = db.session.execute(
        select(TeamMember, User, Team)
        .join(Team, Team.id == TeamMember.team_id)
        .join(User, User.id == TeamMember.user_id)
        .where(Team.proposal_id.in_(proposal_ids))
    ).all()
    team_member_ids = [m[0].id for m in members]

    reflections_by_project_user: dict[tuple[int, int], dict] = {}
    for r in db.session.scalars(
        select(Reflection).where(Reflection.project_id.in_(project_ids))
    ).all():
        reflections_by_project_user.setdefault((r.project_id, r.user_id), {})[r.prompt_kind] = r

    attestations = {
        a.subject_id: a for a in db.session.scalars(
            select(Attestation).where(Attestation.subject_type == "team_member",
                                      Attestation.subject_id.in_(team_member_ids),
                                      Attestation.source_kind == "mentor")
        ).all()
    } if team_member_ids else {}

    milestones_by_project: dict[int, list[str]] = {}
    for project_id, status in db.session.execute(
        select(Milestone.project_id, Milestone.status).where(Milestone.project_id.in_(project_ids))
    ).all():
        milestones_by_project.setdefault(project_id, []).append(status)

    students_by_project: dict[int, list[dict]] = {}
    for team_member, student, team in members:
        project = project_by_proposal_id.get(team.proposal_id)
        if project is None:
            continue
        students_by_project.setdefault(project.id, []).append({
            "student": student,
            "reflections": reflections_by_project_user.get((project.id, student.id), {}),
            "attestation": attestations.get(team_member.id),
        })

    out = []
    for project in projects:
        proposal = proposal_by_id.get(project.proposal_id)
        statuses = milestones_by_project.get(project.id, [])
        out.append({
            "project": project, "proposal": proposal,
            "challenge": challenges.get(proposal.challenge_id) if proposal else None,
            "students": students_by_project.get(project.id, []),
            "milestones_done": statuses.count("done"),
            "milestones_total": len(statuses),
        })
    return out
