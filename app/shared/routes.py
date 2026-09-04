"""Screens that belong to no single module: 1 sign in, 2 notifications, 14 project.

Screens 1 and 2 serve all seven roles; screen 14 is university-owned but read by
industry and government. Putting them here avoids both duplication and an
arbitrary assignment.

A route parses, calls one service function, and renders. It never computes a
score, never queries pgvector, never assembles a metric.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import secure_filename

from .. import notifications, promotion_flow
from ..auth import guards
from ..auth.passwords import PasswordError, hash_password, verify_password
from ..extensions import db
from ..models.accounts import Institution, User
from ..models.challenges import Challenge
from ..models.projects import Deliverable, IPDeclaration, Milestone, Outcome, Project, Startup
from ..models.proposals import Offer, ProjectMentor, Proposal, Team, TeamMember
from ..models.shared import EventLog, Message, Notification, Region, now

bp = Blueprint("shared", __name__, template_folder="templates")

# A real bcrypt hash of a password nobody has. Checking against it when the
# email is unknown costs the same ~200ms as a real check, so the response TIME
# cannot answer the question the single error message refuses to answer:
# "does this address have an account here?" Not a secret - it verifies nothing.
DUMMY_HASH = "$2b$12$riM8o/g1EiTiiVhMMjMowuFxYiA3BZPf8ivmuo.MlzoS.2.XfFG9i"

MAX_EMAIL_CHARS = 255   # users.email is String(255)
MAX_NAME_CHARS = 200    # users.display_name is String(200)

# The tunable numbers, in the order a reader needs them. A value of None is not
# a bug: architecture §6 says a number with no agreed value stays None until the
# user picks it, and the screen shows that rather than inventing a default.
SETTINGS_ON_SCREEN = (
    ("Suggestions shown at the top of a college's list", "MAX_CANDIDATES"),
    ("Days before an unclaimed challenge is escalated", "UNCLAIMED_AFTER_DAYS"),
    ("Reports needed before a pattern is raised", "PROMOTION_MIN_REPORTS"),
    ("Days those reports must fall within", "PROMOTION_WINDOW_DAYS"),
    ("Strong match cut-off", "MATCH_HIGH_THRESHOLD"),
    ("Possible match cut-off", "MATCH_MEDIUM_THRESHOLD"),
    ("Strong gap-match cut-off", "GAPS_HIGH_THRESHOLD"),
    ("Possible gap-match cut-off", "GAPS_MEDIUM_THRESHOLD"),
    ("Photos or documents for full marks", "EVIDENCE_FOR_FULL_MARK"),
    ("Confirmations for full marks", "CONFIRMATIONS_FOR_FULL_MARK"),
)

# The six credibility weights, shown for the same reason as the numbers above:
# they decide every trust figure on the site, so a judge should read them as
# policy rather than take them on faith. config.py's comment claimed these were
# already on screen and they were not - the claim is now true.
WEIGHTS_ON_SCREEN = "CREDIBILITY_WEIGHTS"


@bp.get("/")
def index():
    me = guards.current_user()
    settings = [
        (label, current_app.config.get(key)) for label, key in SETTINGS_ON_SCREEN
    ]
    weights = sorted(
        (current_app.config.get(WEIGHTS_ON_SCREEN) or {}).items(),
        key=lambda kv: -kv[1],
    )
    if me is None:
        return render_template(
            "landing.html", settings=settings, weights=weights, stats=_landing_stats()
        )
    return render_template(
        "home.html", settings=settings, weights=weights, **_home_context(me)
    )


def _count(model, *where):
    from sqlalchemy import func as _f
    q = select(_f.count()).select_from(model)
    for w in where:
        q = q.where(w)
    return db.session.scalar(q) or 0


def _landing_stats() -> dict:
    from ..models.accounts import Institution as _I
    from ..models.challenges import Challenge as _C
    from ..models.reports import Report as _R
    return {
        "problems": _count(_R),
        "challenges": _count(_C),
        "projects": _count(Project),
        "institutions": _count(_I),
        "pilots": _count(Project, Project.selected_for_pilot_at.isnot(None)),
    }


def _home_context(me: User) -> dict:
    from ..models.challenges import Challenge as _C
    from ..models.reports import Report as _R

    ctx = {"greeting": _greeting()}
    if me.role == "citizen":
        ctx["my_reports"] = db.session.scalars(
            select(_R).where(_R.reporter_id == me.id)
            .order_by(_R.created_at.desc()).limit(4)
        ).all()
        ctx["my_count"] = _count(_R, _R.reporter_id == me.id)
        ctx["places"] = {r.id: r for r in db.session.scalars(select(Region)).all()}
    elif me.role in ("student", "faculty", "university_admin"):
        from ..models.challenges import ChallengeAcceptance
        from ..models.proposals import ProjectMentor, Team, TeamMember

        inst = db.session.get(Institution, me.institution_id) if me.institution_id else None
        ctx["institution"] = inst
        ctx["open_challenges"] = _count(_C, _C.visibility_state == "open")
        ctx["report_pool"] = _count(_R)
        ctx["recent"] = db.session.scalars(
            select(EventLog).order_by(EventLog.created_at.desc()).limit(6)
        ).all()

        # "Impact at a glance" — every figure counted from live rows, no stored
        # totals and no year-on-year delta (there is no historical series to
        # compare against, and inventing one would be a fabricated number).
        from ..models.accounts import Partner as _P
        ctx["impact"] = {
            "citizens": db.session.scalar(
                select(db.func.count(db.func.distinct(_R.reporter_id)))
            ) or 0,
            "partners": _count(_P),
            "projects": _count(Project),
            "communities": db.session.scalar(
                select(db.func.count(db.func.distinct(_R.region_id)))
                .where(_R.region_id.isnot(None))
            ) or 0,
        }

        if me.role == "university_admin":
            ctx["my_projects"] = db.session.scalar(
                select(db.func.count()).select_from(Project)
                .join(Proposal, Proposal.id == Project.proposal_id)
                .where(Proposal.institution_id == me.institution_id)
            ) or 0 if inst else 0
            accepted = {
                a.challenge_id for a in db.session.scalars(
                    select(ChallengeAcceptance).where(
                        ChallengeAcceptance.institution_id == me.institution_id
                    )
                ).all()
            } if inst else set()
            open_ids = {c.id for c in db.session.scalars(
                select(_C).where(_C.visibility_state == "open")
            ).all()}
            ctx["to_accept"] = len(open_ids - accepted)

        elif me.role == "faculty":
            ctx["mentee_count"] = db.session.scalar(
                select(db.func.count(db.func.distinct(TeamMember.user_id)))
                .select_from(ProjectMentor)
                .join(Project, Project.id == ProjectMentor.project_id)
                .join(Proposal, Proposal.id == Project.proposal_id)
                .join(Team, Team.proposal_id == Proposal.id)
                .join(TeamMember, TeamMember.team_id == Team.id)
                .where(ProjectMentor.user_id == me.id,
                       ProjectMentor.mentor_kind == "faculty")
            ) or 0
            ctx["mentored_projects"] = db.session.scalar(
                select(db.func.count()).select_from(ProjectMentor)
                .where(ProjectMentor.user_id == me.id,
                       ProjectMentor.mentor_kind == "faculty")
            ) or 0

        else:  # student
            ctx["my_team_projects"] = db.session.scalar(
                select(db.func.count(db.func.distinct(Team.proposal_id)))
                .select_from(TeamMember)
                .join(Team, Team.id == TeamMember.team_id)
                .where(TeamMember.user_id == me.id)
            ) or 0
    elif me.role == "industry_partner":
        from ..models.proposals import Offer as _O
        ctx["matched_count"] = _count(Proposal, Proposal.embedding.isnot(None))
        ctx["my_offers"] = _count(
            _O, _O.partner_id == me.partner_id, _O.state.in_(("open", "accepted"))
        ) if me.partner_id else 0
    elif me.role == "government_officer":
        ctx["total_reports"] = _count(_R)
        ctx["total_challenges"] = _count(_C)
        ctx["pilots"] = _count(Project, Project.selected_for_pilot_at.isnot(None))
    return ctx


def _greeting() -> str:
    from datetime import datetime, timezone
    h = datetime.now(timezone.utc).hour + 5  # rough IST
    h = h % 24
    return "Good morning" if h < 12 else ("Good afternoon" if h < 17 else "Good evening")


# ── Screen 1 ─────────────────────────────────────────────────────────────────

# DEMO ONLY — remove this dict and the `demo` handling below before submission.
# Fills the sign-in form from the header's quick-switch menu so every role can
# be shown in one click during the live demo. No security surface: it only
# ever pre-fills the form fields with the same seeded @demo.local passwords
# already published in this repo's own README/CLAUDE.md.
_DEMO_LOGINS = {
    "citizen": "citizen@demo.local",
    "student": "student1.i1@demo.local",
    "faculty": "faculty.i1@demo.local",
    "admin": "university_admin.i1@demo.local",
    "industry": "partner.p3@demo.local",
    "officer": "government_officer@demo.local",
}
_DEMO_PASSWORD = "unipulse-demo-2026"


@bp.route("/sign-in", methods=["GET", "POST"])
def sign_in_page():
    """All six login types sign in here. Only citizens can self-register."""
    if request.method == "GET":
        demo = _DEMO_LOGINS.get(request.args.get("demo"))
        return render_template(
            "sign_in.html",
            email=demo,
            demo_password=_DEMO_PASSWORD if demo else None,
        )

    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    user = db.session.query(User).filter_by(email=email).one_or_none()

    # ONE message for a wrong email and a wrong password, deliberately: telling
    # them apart would confirm which addresses have accounts here. The dummy
    # check keeps that promise in TIME as well as in words - without it an
    # unknown email returns in ~0ms and a known one in ~200ms, which answers
    # the question with a single request and no guesswork.
    if user is None:
        verify_password(password, DUMMY_HASH)
        ok = False
    else:
        ok = verify_password(password, user.password_hash)
    if not ok:
        return render_template(
            "sign_in.html",
            notice="That email and password do not match an account.",
            email=email,
        ), 401

    target = guards.safe_next(request.args.get("next"), url_for("shared.index"))
    return guards.sign_in(make_response(redirect(target)), user)


@bp.post("/sign-out")
def sign_out():
    return guards.sign_out(make_response(redirect(url_for("shared.sign_in_page"))))


@bp.route("/register", methods=["GET", "POST"])
def register():
    """CITIZENS ONLY, and that is a security decision, not an omission.

    A public form offering "government officer" in a dropdown is a hole: anyone
    could grant themselves pilot-selection rights. The other five login types —
    student, faculty, university admin, industry partner, government officer —
    are SEEDED (build step 7). That is consistent with "seed content, never fake
    computation", and it avoids inventing an account-approval screen, which
    would be a sixteenth.
    """
    if request.method == "GET":
        return render_template("register.html")

    email = (request.form.get("email") or "").strip().lower()
    name = (request.form.get("display_name") or "").strip()

    if not email or not name:
        return render_template(
            "register.html", notice="Enter your name and email address.", email=email, name=name
        ), 400

    # The browser's `required` and `type="email"` are client-side and trivially
    # bypassed. Without a bound here an over-long value reaches the insert and
    # Postgres raises StringDataRightTruncation - a 500 where a sentence would do.
    if len(email) > MAX_EMAIL_CHARS or len(name) > MAX_NAME_CHARS:
        return render_template(
            "register.html",
            notice="That name or email address is too long.",
            email=email[:MAX_EMAIL_CHARS],
            name=name[:MAX_NAME_CHARS],
        ), 400

    if db.session.query(User).filter_by(email=email).one_or_none() is not None:
        return render_template(
            "register.html",
            notice="An account already exists for that email. Sign in instead.",
            email=email,
            name=name,
        ), 400

    try:
        password_hash = hash_password(request.form.get("password") or "")
    except PasswordError as exc:
        return render_template(
            "register.html", notice=str(exc), email=email, name=name
        ), 400

    user = User(
        role="citizen",
        email=email,
        password_hash=password_hash,
        display_name=name,
        organisation_type="citizen",
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        # Two people registering the same address at once: the check above and
        # this commit are not atomic, so the unique constraint on users.email is
        # the real arbiter. Show the sentence that already exists, not a 500.
        db.session.rollback()
        return render_template(
            "register.html",
            notice="An account already exists for that email. Sign in instead.",
            email=email,
            name=name,
        ), 400

    return guards.sign_in(
        make_response(redirect(url_for("shared.index"))), user
    )


# ── Screen 2 · Notification feed ─────────────────────────────────────────────
#
# PS component 7. In-app only in the MVP (decision 19). Any signed-in role has a
# feed; what fills it differs by role. The events themselves are written by the
# routes that cause them, through app/notifications.py.

@bp.get("/notifications")
@guards.login_required
def notifications_feed():
    me = guards.current_user()
    try:
        limit = min(max(int(request.args.get("limit", 15)), 15), 100)
    except (TypeError, ValueError):
        limit = 15
    rows = db.session.execute(
        select(Notification, EventLog)
        .join(EventLog, Notification.event_id == EventLog.id)
        .where(Notification.user_id == me.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit + 1)
    ).all()
    has_more = len(rows) > limit
    rows = rows[:limit]
    feed = [
        {
            "id": n.id,
            "when": n.created_at,
            "unread": n.read_at is None,
            "text": notifications.message_for(e.verb),
            "link": _notification_link(me, e),
        }
        for n, e in rows
    ]
    return render_template("notifications.html", feed=feed, has_more=has_more, next_limit=limit + 15)


@bp.post("/notifications/read")
@guards.login_required
def notifications_read():
    me = guards.current_user()
    db.session.execute(
        Notification.__table__.update()
        .where(Notification.user_id == me.id, Notification.read_at.is_(None))
        .values(read_at=now())
    )
    db.session.commit()
    return redirect(url_for("shared.notifications_feed"))


def _notification_link(me: User, event: EventLog) -> str:
    """Where a notification takes each role. A citizen cannot open a university
    screen, so their notifications lead back to their own reports."""
    if me.role == "citizen":
        return url_for("citizen.report_list", mine=1)
    if event.subject_type == "challenge":
        return url_for("university.detail", challenge_id=event.subject_id)
    if event.subject_type == "project":
        return url_for("shared.project", project_id=event.subject_id)
    if event.subject_type == "user" and event.verb == "mentor_attested":
        return url_for("university.ledger", student_id=event.subject_id)
    if event.subject_type == "report":
        return url_for("citizen.report_detail", report_id=event.subject_id)
    return url_for("shared.index")


def _team_user_ids(proposal_id: int) -> set[int]:
    return set(db.session.scalars(
        select(TeamMember.user_id)
        .join(Team, TeamMember.team_id == Team.id)
        .where(Team.proposal_id == proposal_id)
    ).all())


# ── Screen 14 · Project ──────────────────────────────────────────────────────
#
# University-owned; industry and government read it (its own definition in
# "Roles and screens"). No blueprint-wide guard here — screens 1/2 must stay
# reachable signed OUT — so each route checks its own permission, the same
# shape as citizen/routes.py's _own_report_or_404.
#
# THE INDUSTRY INVARIANT APPLIES HERE TOO: a message's author is shown by
# ROLE, never by name, to an industry viewer — the same "by discipline, never
# by name" rule industry/routes.py already applies to a team.

@bp.get("/project/<int:project_id>")
@guards.login_required
def project(project_id: int):
    proj = db.session.get(Project, project_id)
    if proj is None:
        abort(404)
    proposal_row = db.session.get(Proposal, proj.proposal_id)
    challenge = db.session.get(Challenge, proposal_row.challenge_id)
    me = guards.current_user()
    access = _can_view_and_owns(me, proposal_row)
    if access is None:
        abort(403)
    can_manage = access is True

    milestones = db.session.scalars(
        select(Milestone).where(Milestone.project_id == project_id).order_by(Milestone.seq)
    ).all()
    deliverables = db.session.scalars(
        select(Deliverable).where(Deliverable.project_id == project_id)
        .order_by(Deliverable.created_at.desc())
    ).all()
    ip_declarations = db.session.scalars(
        select(IPDeclaration).where(IPDeclaration.project_id == project_id)
        .order_by(IPDeclaration.created_at.desc())
    ).all()
    startups = db.session.scalars(
        select(Startup).where(Startup.project_id == project_id)
        .order_by(Startup.created_at.desc())
    ).all()
    events = db.session.scalars(
        select(EventLog).where(
            (EventLog.subject_type == "project") & (EventLog.subject_id == project_id)
        ).order_by(EventLog.created_at.desc()).limit(20)
    ).all()
    messages = [
        {"message": m, "author": _author_label(m.author_id, me.role)}
        for m in db.session.scalars(
            select(Message).where(Message.project_id == project_id)
            .order_by(Message.created_at)
        ).all()
    ]
    open_offers = db.session.scalars(
        select(Offer).where(Offer.subject_type == "proposal",
                             Offer.subject_id == proposal_row.id, Offer.state == "open")
    ).all() if can_manage else []
    outcome = db.session.scalar(select(Outcome).where(Outcome.project_id == project_id))
    mentor = db.session.scalars(
        select(ProjectMentor).where(ProjectMentor.project_id == project_id,
                                     ProjectMentor.mentor_kind == "faculty")
    ).first()

    return render_template(
        "project.html",
        project=proj, proposal=proposal_row, challenge=challenge,
        institution=db.session.get(Institution, proposal_row.institution_id),
        mentor=db.session.get(User, mentor.user_id) if mentor else None,
        milestones=milestones, deliverables=deliverables, ip_declarations=ip_declarations,
        startups=startups, events=events, messages=messages, open_offers=open_offers,
        outcome=outcome, can_manage=can_manage,
        can_select_pilot=(me.role == "government_officer" and proj.selected_for_pilot_at is None
                           and _officer_covers(me, challenge.region_id)),
        milestone_statuses=("pending", "in_progress", "done", "missed"),
        deliverable_kinds=("document", "prototype", "dataset", "test_result", "presentation"),
        ip_kinds=("patent", "copyright", "design", "trademark", "trade_secret"),
        dropped=request.args.get("dropped"),
    )


@bp.post("/project/<int:project_id>/milestone/<int:milestone_id>/status")
def set_milestone_status(project_id: int, milestone_id: int):
    milestone = _owned_milestone_or_404(project_id, milestone_id)
    status = request.form.get("status")
    if status in ("pending", "in_progress", "done", "missed") and status != milestone.status:
        milestone.status = status
        db.session.add(EventLog(actor_id=guards.current_user().id, subject_type="project",
                                 subject_id=project_id, verb=f"milestone_{status}"))
        db.session.commit()
    return redirect(url_for("shared.project", project_id=project_id))


@bp.post("/project/<int:project_id>/deliverable")
def add_deliverable(project_id: int):
    proposal_row = _managed_project_or_404(project_id)
    kind = request.form.get("kind")
    title = (request.form.get("title") or "").strip()
    upload = request.files.get("file")
    if kind not in ("document", "prototype", "dataset", "test_result", "presentation") or not title:
        return redirect(url_for("shared.project", project_id=project_id))

    path = None
    dropped = None
    if upload and upload.filename:
        allowed = current_app.config["ALLOWED_UPLOAD_EXTENSIONS"]
        # THE EXTENSION COMES FROM THE RAW FILENAME, NOT secure_filename()'S
        # OUTPUT — the Hindi-filename bug from screen 3's evidence upload
        # (secure_filename strips non-ASCII, taking the extension with it).
        suffix = Path(upload.filename).suffix.lower().lstrip(".")
        if suffix in allowed:
            folder = Path(current_app.config["UPLOAD_FOLDER"])
            folder.mkdir(parents=True, exist_ok=True)
            stored = f"{uuid.uuid4().hex}.{suffix}"
            upload.save(folder / stored)
            path = f"uploads/{stored}"
        else:
            # A rejected file used to vanish silently — the deliverable row
            # saved with path=None and no word to the person who attached it,
            # decision 55's "silently dropped upload" bug reintroduced here.
            dropped = secure_filename(upload.filename) or "that file"

    db.session.add(Deliverable(project_id=project_id, kind=kind, title=title, path=path))
    db.session.add(EventLog(actor_id=guards.current_user().id, subject_type="project",
                             subject_id=project_id, verb="deliverable_added"))
    db.session.commit()
    return redirect(url_for("shared.project", project_id=project_id, dropped=dropped))


@bp.post("/project/<int:project_id>/ip")
def add_ip(project_id: int):
    """We RECORD; we never adjudicate ownership (decision 19)."""
    proposal_row = _managed_project_or_404(project_id)
    kind = request.form.get("kind")
    title = (request.form.get("title") or "").strip()
    if kind not in ("patent", "copyright", "design", "trademark", "trade_secret") or not title:
        return redirect(url_for("shared.project", project_id=project_id))
    db.session.add(IPDeclaration(project_id=project_id, kind=kind, title=title,
                                  filed_by=guards.current_user().id))
    db.session.add(EventLog(actor_id=guards.current_user().id, subject_type="project",
                             subject_id=project_id, verb="ip_declared"))
    db.session.commit()
    return redirect(url_for("shared.project", project_id=project_id))


@bp.post("/project/<int:project_id>/startup")
def add_startup(project_id: int):
    """"Startups created" is a named PS component 6 dashboard field
    (decision 36) — nothing counts it unless a row exists here."""
    proposal_row = _managed_project_or_404(project_id)
    name = (request.form.get("name") or "").strip()
    if not name:
        return redirect(url_for("shared.project", project_id=project_id))
    db.session.add(Startup(project_id=project_id, name=name))
    db.session.add(EventLog(actor_id=guards.current_user().id, subject_type="project",
                             subject_id=project_id, verb="startup_recorded"))
    db.session.commit()
    return redirect(url_for("shared.project", project_id=project_id))


@bp.post("/project/<int:project_id>/message")
def post_message(project_id: int):
    proj = db.session.get(Project, project_id)
    proposal_row = db.session.get(Proposal, proj.proposal_id) if proj else None
    me = guards.current_user()
    if proj is None or _can_view_and_owns(me, proposal_row) is None:
        abort(404)
    body = (request.form.get("body") or "").strip()
    if body:
        db.session.add(Message(project_id=project_id, author_id=me.id, body=body))
        db.session.commit()
    return redirect(url_for("shared.project", project_id=project_id))


@bp.post("/project/<int:project_id>/offer/<int:offer_id>/accept")
@guards.roles_required("university_admin")
def accept_offer(project_id: int, offer_id: int):
    """The action screens 12-13 deliberately left undone: nothing binds until
    the UNIVERSITY accepts (decision 7), and that is here, not on the
    industry side."""
    proposal_row = _managed_project_or_404(project_id)
    offer = db.session.get(Offer, offer_id)
    if (offer is None or offer.subject_type != "proposal"
            or offer.subject_id != proposal_row.id or offer.state != "open"):
        abort(404)
    offer.state = "accepted"
    db.session.add(EventLog(actor_id=guards.current_user().id, subject_type="offer",
                             subject_id=offer.id, verb="accepted"))
    notifications.notify(
        _team_user_ids(proposal_row.id), verb="offer_accepted",
        subject_type="project", subject_id=project_id,
        actor_id=guards.current_user().id,
    )
    db.session.commit()
    return redirect(url_for("shared.project", project_id=project_id))


@bp.post("/project/<int:project_id>/select-pilot")
@guards.roles_required("government_officer")
def select_pilot(project_id: int):
    """Selection happens ONCE, at deployment (decision 9), scoped to the
    officer covering the challenge's region (decision 13)."""
    me = guards.current_user()
    proj = db.session.get(Project, project_id)
    if proj is None or proj.selected_for_pilot_at is not None:
        abort(404)
    proposal_row = db.session.get(Proposal, proj.proposal_id)
    challenge = db.session.get(Challenge, proposal_row.challenge_id)
    if not _officer_covers(me, challenge.region_id):
        abort(403)
    proj.selected_for_pilot_at = now()
    proj.selected_by = me.id
    db.session.add(EventLog(actor_id=me.id, subject_type="project",
                             subject_id=project_id, verb="selected_for_pilot"))
    # Both audiences hear it: the citizens who reported the problem, and the
    # student team whose work was chosen.
    notifications.notify(
        promotion_flow.reporters_of(challenge) | _team_user_ids(proposal_row.id),
        verb="pilot_selected", subject_type="project", subject_id=project_id,
        actor_id=me.id,
    )
    db.session.commit()
    return redirect(url_for("shared.project", project_id=project_id))


# ── helpers ──────────────────────────────────────────────────────────────────

def _can_view_and_owns(me: User, proposal_row: Proposal):
    """True if this viewer may MANAGE the project (milestones, deliverables,
    messages), False if they may only READ it, None if they may not see it.

      university_admin        manage any project at their college
      faculty                 manage a project they mentor; read the rest
      student                 manage a project they are on the team of; read the rest
      industry / government   read any project

    A student running their own project is the point of "the student works on
    it and shows their expertise" — deliverables and progress are theirs to log.
    """
    if me.role in ("student", "faculty", "university_admin"):
        if me.institution_id != proposal_row.institution_id:
            return None
        if me.role == "university_admin":
            return True
        if me.role == "faculty":
            return _faculty_mentors(me.id, proposal_row.id)
        return _student_on_team(me.id, proposal_row.id)
    if me.role in ("industry_partner", "government_officer"):
        return False
    return None


def _student_on_team(user_id: int, proposal_id: int) -> bool:
    return db.session.scalar(
        select(TeamMember.id)
        .join(Team, Team.id == TeamMember.team_id)
        .where(Team.proposal_id == proposal_id, TeamMember.user_id == user_id)
    ) is not None


def _faculty_mentors(user_id: int, proposal_id: int) -> bool:
    return db.session.scalar(
        select(ProjectMentor.id)
        .join(Project, Project.id == ProjectMentor.project_id)
        .where(Project.proposal_id == proposal_id,
               ProjectMentor.mentor_kind == "faculty",
               ProjectMentor.user_id == user_id)
    ) is not None


def _managed_project_or_404(project_id: int) -> Proposal:
    """Returns the owning proposal — every caller writes with the route's own
    project_id, never proj.id, so the Project row itself is never returned."""
    proj = db.session.get(Project, project_id)
    if proj is None:
        abort(404)
    proposal_row = db.session.get(Proposal, proj.proposal_id)
    me = guards.current_user()
    if _can_view_and_owns(me, proposal_row) is not True:
        abort(403)
    return proposal_row


def _owned_milestone_or_404(project_id: int, milestone_id: int) -> Milestone:
    _managed_project_or_404(project_id)
    milestone = db.session.get(Milestone, milestone_id)
    if milestone is None or milestone.project_id != project_id:
        abort(404)
    return milestone


def _officer_covers(officer: User, region_id: int | None) -> bool:
    """Is `region_id` inside the district/department the officer is scoped to?

    Walks the region tree's parent_id chain rather than requiring an exact
    match — a challenge raised in a ward must still be covered by the officer
    scoped to its district. Capped at 10 hops: the tree is at most six levels
    deep (state..village), so a longer chain means bad data, not a real path.
    """
    if officer.scoped_region_id is None or region_id is None:
        return False
    if officer.scoped_region_id == region_id:
        return True
    node = db.session.get(Region, region_id)
    hops = 0
    while node is not None and node.parent_id is not None and hops < 10:
        if node.parent_id == officer.scoped_region_id:
            return True
        node = db.session.get(Region, node.parent_id)
        hops += 1
    return False


def _author_label(author_id: int, viewer_role: str) -> str:
    """By ROLE, never by name, for an industry viewer — the same "by
    discipline, never by name" rule industry/routes.py applies to a team."""
    author = db.session.get(User, author_id)
    if author is None:
        return "someone since removed"
    if viewer_role == "industry_partner":
        return author.role.replace("_", " ")
    return author.display_name
