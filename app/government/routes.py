"""Screen 15 — the government dashboard. Two tabs, government officer only.

    Analytics    every PS component 6 metric, COUNTED from live rows on this
                 page load. Nothing is stored; there is no metrics table.
    Signal pool  the raw report pool, patterns surfaced first — "what keeps
                 coming back, and which repairs did not hold" (Q6). This is the
                 government's own product: where to send a repair crew, as
                 opposed to the challenge board, which is the university's.

A route parses and renders. The counting is plain GROUP BY here; the only
JUDGEMENT — where a figure honestly reads "awaiting data" rather than "0", and
whether a cluster is a pattern — lives in services/ (analytics.py, promotion.py),
so it is testable with no database.

NOT SCOPED TO THE OFFICER'S DISTRICT, deliberately: PS component 6 asks for a
view "across districts and sectors", so the district IS a dimension of the
drill-down here, not a filter on top of it. A per-district officer view would be
a filter added later; it is not what this screen is.
"""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, current_app, render_template, request
from sqlalchemy import func, select

from ..auth import guards
from ..extensions import db
from ..models.accounts import Institution, Partner
from ..models.challenges import Challenge, ChallengeAcceptance
from ..models.projects import IPDeclaration, Milestone, Outcome, Project, Startup
from ..models.proposals import Offer, Proposal
from ..models.reports import Cluster, Report
from ..models.shared import Domain, Region
from ..services import analytics, promotion

# The template is government_dashboard.html, NOT dashboard.html. Flask searches
# every blueprint's template_folder by registration order, so a bare
# "dashboard.html" here resolves to university/templates/dashboard.html — which
# renders with a 200 and no error, the same shape as slice 9's /report route
# collision. Template basenames are unique across this project for that reason.
bp = Blueprint("government", __name__, template_folder="templates")

# Allow-list, blueprint-wide — the same shape as the industry blueprint. A role
# nobody named here cannot reach the dashboard, and a role added later is denied
# by default rather than granted.
bp.before_request(guards.only("government_officer"))

RECENT_REPORTS = 25

# The acceptance states that mean "this college is entering a team". `declined`
# (ACCEPTANCE_STATES also carries it) is not one of them.
ACTIVE_ACCEPTANCE = ("proposed", "accepted", "assigned")


@bp.get("/government")
def dashboard():
    tab = request.args.get("tab", "analytics")
    if tab == "signal":
        return render_template("government_dashboard.html", tab="signal", **_signal_pool())
    return render_template("government_dashboard.html", tab="analytics", **_analytics())


# ── Analytics ────────────────────────────────────────────────────────────────

def _analytics() -> dict:
    """Every figure counted from real rows, grouped for a reader scanning fast.

    One grouped query per dimension, never one per row — the N+1 shape the rest
    of this codebase has fixed five times over.
    """
    domain_name = {d.id: d.name for d in db.session.scalars(select(Domain)).all()}
    regions = {r.id: r for r in db.session.scalars(select(Region)).all()}
    institution_name = {i.id: i.name for i in db.session.scalars(select(Institution)).all()}
    partner_name = {p.id: p.name for p in db.session.scalars(select(Partner)).all()}

    # ── submissions, by sector and by district ───────────────────────────────
    reports_by_domain = dict(db.session.execute(
        select(Report.domain_id, func.count()).group_by(Report.domain_id)
    ).all())
    total_reports = sum(reports_by_domain.values())
    # NULL domain is an explicitly supported state — a report kept through a
    # Cohere outage (decision 53/55). It is a real report but NOT a theme, so it
    # does not count towards "across N of the ten themes"; it still shows as a
    # "Topic not decided" row in the breakdown below.
    sectors_touched = sum(1 for did, n in reports_by_domain.items() if did is not None and n)

    # Keyed by the DISTRICT'S id, never its name: "Aurangabad" and friends recur
    # across states, and once a second region tree is loaded (decision 29's state
    # selector) a name key would merge two real districts into one row.
    district_reports: dict[int, int] = {}
    district_unplaced = 0
    for region_id, n in db.session.execute(
        select(Report.region_id, func.count()).group_by(Report.region_id)
    ).all():
        district = _district_of(region_id, regions)
        if district is None:
            district_unplaced += n
        else:
            district_reports[district.id] = district_reports.get(district.id, 0) + n

    # ── challenges, and how many still have no team ──────────────────────────
    challenges = db.session.scalars(select(Challenge)).all()
    challenges_by_domain: dict[int | None, int] = {}
    for c in challenges:
        challenges_by_domain[c.domain_id] = challenges_by_domain.get(c.domain_id, 0) + 1
    acceptances = db.session.scalars(select(ChallengeAcceptance)).all()
    # A DECLINED acceptance is not a team being entered — treating it as one
    # would hide a challenge from "awaiting a college" and mislabel the
    # declining institution as a participant. Allow-list, same as only().
    live_acceptances = [a for a in acceptances if a.state in ACTIVE_ACCEPTANCE]
    accepted_challenge_ids = {a.challenge_id for a in live_acceptances}
    no_takers = sum(1 for c in challenges if c.id not in accepted_challenge_ids)

    # ── institutional participation ─────────────────────────────────────────
    proposals = db.session.scalars(select(Proposal)).all()
    accepted_by_inst: dict[int, set[int]] = {}
    for a in live_acceptances:
        accepted_by_inst.setdefault(a.institution_id, set()).add(a.challenge_id)
    proposals_by_inst: dict[int, int] = {}
    for p in proposals:
        proposals_by_inst[p.institution_id] = proposals_by_inst.get(p.institution_id, 0) + 1
    participating = set(accepted_by_inst) | set(proposals_by_inst)

    # ── industry involvement ────────────────────────────────────────────────
    offers = db.session.scalars(select(Offer)).all()
    live_offers = [o for o in offers if o.state in ("open", "accepted")]
    engaged_partners = {o.partner_id for o in live_offers}
    offers_by_partner: dict[int, list[str]] = {}
    for o in live_offers:
        offers_by_partner.setdefault(o.partner_id, []).append(o.state)

    # ── delivery ────────────────────────────────────────────────────────────
    projects = db.session.scalars(select(Project)).all()
    running = sum(1 for p in projects if p.status == "active")
    completed = sum(1 for p in projects if p.status == "completed")
    project_ids = [p.id for p in projects]
    proposal_title = {p.id: p.title for p in proposals}
    milestone_rows = db.session.execute(
        select(Milestone.project_id, Milestone.status).where(Milestone.project_id.in_(project_ids))
    ).all() if project_ids else []
    done_by_project: dict[int, int] = {}
    total_by_project: dict[int, int] = {}
    for project_id, status in milestone_rows:
        total_by_project[project_id] = total_by_project.get(project_id, 0) + 1
        if status == "done":
            done_by_project[project_id] = done_by_project.get(project_id, 0) + 1
    done_total = sum(done_by_project.values())
    milestones_total = len(milestone_rows)
    piloted = sum(1 for p in projects if p.selected_for_pilot_at is not None)

    ip_by_status = dict(db.session.execute(
        select(IPDeclaration.status, func.count()).group_by(IPDeclaration.status)
    ).all())
    ip_total = sum(ip_by_status.values())
    startup_total = db.session.scalar(select(func.count()).select_from(Startup)) or 0
    outcomes_by_status = dict(db.session.execute(
        select(Outcome.status, func.count()).group_by(Outcome.status)
    ).all())

    # ── shape into metric blocks ────────────────────────────────────────────
    reach = [
        {
            "label": "Problems reported",
            "figure": analytics.tally(total_reports),
            "reason": (
                f"Across {sectors_touched} of the ten themes."
                if total_reports else "No reports yet."
            ),
            "rows": _ranked(reports_by_domain, domain_name, "Topic not decided"),
        },
        {
            "label": "Districts they came from",
            "figure": analytics.tally(len(district_reports)),
            "reason": "Where reports were filed, rolled up from the block they name.",
            "rows": [
                (regions[did].name if did in regions else "Place not given", str(n))
                for did, n in sorted(district_reports.items(), key=lambda kv: (-kv[1], kv[0]))
            ] + ([("Place not given", str(district_unplaced))] if district_unplaced else []),
        },
    ]

    if not challenges:
        challenge_reason = "No pattern has been raised as a challenge yet."
    elif no_takers:
        challenge_reason = f"{no_takers} still waiting for a college to enter a team."
    else:
        challenge_reason = "Every raised challenge has a college working on it."

    participation = [
        {
            "label": "Challenges raised",
            "figure": analytics.tally(len(challenges)),
            "reason": challenge_reason,
            "rows": _ranked(challenges_by_domain, domain_name, "Topic not decided")
                    + [("Awaiting a college", str(no_takers))],
        },
        {
            "label": "Colleges taking part",
            "figure": analytics.tally(len(participating)),
            "reason": "Every institution that has accepted a challenge or sent a proposal.",
            "rows": [
                (
                    institution_name.get(i, "Unknown institution"),
                    f"{len(accepted_by_inst.get(i, ()))} accepted, "
                    f"{proposals_by_inst.get(i, 0)} proposal"
                    f"{'' if proposals_by_inst.get(i, 0) == 1 else 's'}",
                )
                for i in sorted(
                    participating,
                    key=lambda i: (-len(accepted_by_inst.get(i, ())), institution_name.get(i, "")),
                )
            ],
        },
        {
            "label": "Industry involvement",
            "figure": analytics.tally(len(engaged_partners)),
            "reason": (
                f"{len(live_offers)} live or accepted offer"
                f"{'' if len(live_offers) == 1 else 's'} on the table."
            ),
            "rows": [
                (
                    partner_name.get(pid, "Unknown partner"),
                    ", ".join(sorted(states)),
                )
                for pid, states in sorted(
                    offers_by_partner.items(),
                    key=lambda kv: partner_name.get(kv[0], ""),
                )
            ],
        },
    ]

    delivery = [
        {
            "label": "Project progress",
            "figure": analytics.completion(done_total, milestones_total),
            "pct": round(done_total / milestones_total * 100) if milestones_total else None,
            "reason": (
                f"{running} running"
                + (f", {completed} completed" if completed else "")
                + f" · {piloted} selected for a pilot."
            ),
            "rows": [
                (
                    proposal_title.get(p.proposal_id, "Untitled project"),
                    f"{done_by_project.get(p.id, 0)} of {total_by_project.get(p.id, 0)}"
                    + (" · pilot" if p.selected_for_pilot_at is not None else ""),
                )
                for p in projects
            ],
        },
        {
            "label": "Patents and IP filed",
            "figure": analytics.recorded(ip_total),
            "reason": "Declarations only — the platform records IP, it does not decide who owns it.",
            "rows": [(status, str(n)) for status, n in sorted(ip_by_status.items())],
        },
        {
            "label": "Startups created",
            "figure": analytics.recorded(startup_total),
            "reason": "A registered company that came out of a project.",
            "rows": [],
        },
        {
            "label": "Community impact",
            "figure": analytics.impact(outcomes_by_status),
            "reason": (
                "An outcome is verified only when a project attaches real "
                "before-and-after evidence. It is never assumed from a finished project."
            ),
            "rows": [(status.replace("_", " "), str(n))
                     for status, n in sorted(outcomes_by_status.items())],
        },
    ]

    return {"reach": reach, "participation": participation, "delivery": delivery}


# ── Signal pool ──────────────────────────────────────────────────────────────

def _signal_pool() -> dict:
    """Patterns first (Q6): a problem reported again after a repair, a cluster
    dense enough to promote, a place with two kinds of problem at once. Then the
    full pool beneath, newest first, with a link to the map."""
    now = datetime.now(timezone.utc)
    window_days = current_app.config["PROMOTION_WINDOW_DAYS"]
    min_reports = current_app.config["PROMOTION_MIN_REPORTS"]

    domain_name = {d.id: d.name for d in db.session.scalars(select(Domain)).all()}
    regions = {r.id: r for r in db.session.scalars(select(Region)).all()}

    reports = db.session.scalars(select(Report)).all()
    by_cluster: dict[int, list[Report]] = {}
    domains_in_region: dict[int, set[int]] = {}
    for r in reports:
        if r.cluster_id is not None:
            by_cluster.setdefault(r.cluster_id, []).append(r)
        if r.region_id is not None and r.domain_id is not None:
            domains_in_region.setdefault(r.region_id, set()).add(r.domain_id)

    challenges = db.session.scalars(select(Challenge)).all()
    # Which clusters already carry a Challenge row — so a promoted cluster reads
    # "raised as a challenge" only when one genuinely was, not just when it meets
    # the bar. There is no promotion -> challenge wiring in the MVP; the seed
    # creates the challenge directly, so the two can diverge.
    raised_cluster_ids = {c.cluster_id for c in challenges if c.cluster_id is not None}

    patterns = []
    for cluster in db.session.scalars(select(Cluster)).all():
        members = by_cluster.get(cluster.id, [])
        in_window = sum(
            1 for r in members
            if promotion.within_window(_aware(r.created_at), now, window_days)
        )
        recurred = _recurred_after_repair(members)
        cycles = promotion.season_cycles_in([_aware(r.created_at) for r in members])
        # "Two kinds of problem in ONE PLACE" — the place is where the cluster's
        # own reports were filed, not cluster.region_id, which can sit at a
        # different tree level and would then match nothing.
        here: set[int] = set()
        for r in members:
            here |= domains_in_region.get(r.region_id, set())
        other_domains = len(here - {cluster.domain_id})
        human_flagged = any(r.status == "recurred" for r in members)

        verdict = promotion.assess(
            reports_in_window=in_window,
            recurred_after_repair=recurred,
            season_cycles=cycles,
            other_domains_here=other_domains,
            human_flagged=human_flagged,
            min_reports=min_reports,
            window_days=window_days,
        )
        patterns.append({
            "place": regions.get(cluster.region_id),
            "domain": domain_name.get(cluster.domain_id, "Topic not decided"),
            "count": len(members),
            "recurred": recurred,
            "verdict": verdict,
            "raised": cluster.id in raised_cluster_ids,
            "next_step": promotion.what_would_promote_it(verdict, in_window, min_reports),
        })
    # Promoted first; within those, a repair that did not hold first (strongest
    # signal); then busiest. Verdict.fired is already strongest-first.
    patterns.sort(key=lambda p: (not p["verdict"].promote, not p["recurred"], -p["count"]))

    try:
        limit = min(max(int(request.args.get("limit", RECENT_REPORTS)), RECENT_REPORTS), 200)
    except (TypeError, ValueError):
        limit = RECENT_REPORTS
    recent = db.session.scalars(
        select(Report).order_by(Report.created_at.desc(), Report.id.desc()).limit(limit + 1)
    ).all()
    has_more = len(recent) > limit
    recent = recent[:limit]

    return {
        "patterns": patterns,
        "unclaimed": _unclaimed(challenges, now, regions, domain_name),
        "unclaimed_after": current_app.config["UNCLAIMED_AFTER_DAYS"],
        "recent": recent,
        "has_more": has_more,
        "next_limit": limit + RECENT_REPORTS,
        "places": regions,
        "domains": domain_name,
    }


def _unclaimed(challenges, now: datetime, regions: dict, domain_name: dict) -> list[dict]:
    """Challenges nobody has accepted, past the escalation window.

    DERIVED LIVE, not read from challenges.visibility_state — the same
    "derived, never stored" pattern as the credibility score and the routing
    rank. There is no sweep job writing that column and the MVP does not need
    one; the dashboard just asks the question when it renders.
    """
    cutoff_days = current_app.config["UNCLAIMED_AFTER_DAYS"]
    accepted_ids = {
        a.challenge_id for a in db.session.scalars(select(ChallengeAcceptance)).all()
        if a.state in ACTIVE_ACCEPTANCE
    }
    out = []
    for c in challenges:
        if c.id in accepted_ids:
            continue
        age_days = (now - _aware(c.created_at)).days
        if age_days >= cutoff_days:
            out.append({
                "challenge": c,
                "age_days": age_days,
                "place": regions.get(c.region_id),
                "domain": domain_name.get(c.domain_id, "Topic not decided"),
            })
    out.sort(key=lambda u: -u["age_days"])
    return out


# ── helpers ──────────────────────────────────────────────────────────────────

def _ranked(counts: dict, names: dict, missing: str) -> list[tuple[str, str]]:
    """A count-by-something dict as (name, "count") pairs, largest first."""
    return [
        (names.get(key, missing), str(n))
        for key, n in sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0])))
    ]


def _district_of(region_id: int | None, regions: dict):
    """The district Region a block sits under, or None. Walk parent_id, capped at
    10 hops (the tree is six levels deep, so a longer chain is bad data)."""
    node = regions.get(region_id)
    hops = 0
    while node is not None and node.level != "district" and node.parent_id and hops < 10:
        node = regions.get(node.parent_id)
        hops += 1
    return node if node is not None and node.level == "district" else None


def _aware(value: datetime) -> datetime:
    """Neon returns aware datetimes for timezone=True columns, but a naive one
    from anywhere else would crash the subtraction in promotion.within_window."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _recurred_after_repair(reports: list[Report]) -> bool:
    """A report that arrived AFTER another in the same cluster was marked
    repaired — the strongest promotion signal there is."""
    for repaired in [r for r in reports if r.resolved_at is not None]:
        cutoff = _aware(repaired.resolved_at)
        if any(_aware(o.created_at) > cutoff for o in reports if o.id != repaired.id):
            return True
    return False
