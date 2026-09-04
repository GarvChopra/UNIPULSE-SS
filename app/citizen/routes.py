"""Screens 3 and 4 — reporting a problem, and seeing what has been reported.

Screen 3 is where the platform meets the public, and Q6 governs it completely:
EVERY REPORT IS ACCEPTED. Never rejected for being alone, never edited, never
overwritten. A single report simply never reaches a university on its own — the
challenge board is protected by the promotion criteria, not by turning people
away at the door.

THE DUPLICATE CHECK LIVES INSIDE THIS FLOW, NOT ON A SCREEN OF ITS OWN. The
report is saved FIRST and the question is asked after, which is the order the
invariants require: acceptance cannot depend on the answer, and an abandoned
answer must not lose someone's report.

A route parses, calls one service function, and renders. It never computes a
score and never runs a cosine similarity itself.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    redirect,
    render_template,
    request,
    url_for,
)
from geoalchemy2 import WKTElement
from sqlalchemy import and_, false, func, or_, select
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import secure_filename

from .. import notifications, promotion_flow
from ..auth import guards
from ..extensions import db
from ..models.accounts import User
from ..models.reports import Cluster, Report, ReportLink
from ..models.shared import Attestation, Domain, Evidence, EventLog, Region
from ..services import classification, credibility, drafting, duplicates
from ..services.embeddings import EmbeddingError, embed_document, embed_query
from ..services.matching import Candidate


def _draft_challenge(texts, domain_name, place_name):
    """Groq drafts the challenge statement (decision 25); a plain assembled
    statement is the fallback so a Groq outage never stops promotion."""
    try:
        return drafting.draft_challenge_statement(
            texts, domain_name, place_name,
            api_key=current_app.config["GROQ_API_KEY"],
            model=current_app.config["GROQ_MODEL"],
        )
    except drafting.DraftingError:
        return drafting.assembled_statement(texts, domain_name, place_name)

bp = Blueprint("citizen", __name__, template_folder="templates")

# Screen 3 is the ONLY place a member of the public creates something, so the
# blueprint guard is deliberately wide: every role may report a problem. A
# faculty member noticing a broken handpump is still a person on a street.
bp.before_request(guards.signed_in())

MAX_REPORT_CHARS = 4000

LANGUAGES = (("en", "English"), ("hi", "हिंदी (Hindi)"), ("hinglish", "Hinglish"))


# ── Screen 3 · Submit a report ───────────────────────────────────────────────

@bp.route("/report", methods=["GET", "POST"])
def submit():
    if request.method == "GET":
        return render_template("submit.html", **_form_context())

    text = (request.form.get("raw_text") or "").strip()
    language = request.form.get("language") or "en"
    region_id = request.form.get("region_id") or ""

    if not text:
        return render_template(
            "submit.html",
            notice="Please describe the problem before sending it.",
            **_form_context(),
        ), 400
    if len(text) > MAX_REPORT_CHARS:
        # The browser's maxlength is client-side and trivially bypassed. Without
        # a bound here an oversized value reaches the insert; reports.raw_text is
        # Text so it would not truncate, but an unbounded body is a trust
        # boundary and this is where it is closed.
        return render_template(
            "submit.html",
            notice="That description is too long. Please shorten it.",
            **_form_context(),
        ), 400
    if language not in dict(LANGUAGES):
        language = "en"

    point, point_error = _read_point(request.form)
    if point_error:
        return render_template(
            "submit.html", notice=point_error, **_form_context()
        ), 400

    # THE LEVEL IS CHECKED, NOT JUST THE ID. The form offers only blocks, but a
    # posted id is whatever the client sends, and a DISTRICT id is a real row
    # that saves happily. It would then be invisible to everything that matters:
    # promotion counts density at PROMOTION_REGION_LEVEL, and _nearby() matches
    # on the exact region, so the report would join no pattern and be compared
    # against nothing. Nothing errors — the report simply goes nowhere, which is
    # the one outcome Q6's "every report is accepted" is meant to prevent.
    region = None
    if region_id.isdigit():
        region = db.session.get(Region, int(region_id))
    if region is None or region.level != current_app.config["PROMOTION_REGION_LEVEL"]:
        return render_template(
            "submit.html",
            notice="Please choose where the problem is, from the list.",
            **_form_context(),
        ), 400

    # The report is created and saved BEFORE anything is compared or classified.
    # Q6: acceptance is unconditional, so it must not depend on Cohere being
    # reachable, on a domain being decidable, or on the reporter answering a
    # follow-up question.
    report = Report(
        reporter_id=guards.current_user().id,
        region_id=region.id,
        raw_text=text,
        language=language,
        status="open",
        # OPTIONAL, and that is deliberate. PS component 1 asks for
        # "geographical location", and the region above already satisfies it.
        # The exact point is a bonus that makes distance and PostGIS density
        # possible - it must never become a reason to refuse someone's report.
        location=point,
    )
    db.session.add(report)
    db.session.flush()          # gives report.id for the evidence rows below

    rejected = _save_evidence(report)

    # TWO EMBEDDINGS, AND THE REASON IS THE ASYMMETRY RULE, NOT CARELESSNESS.
    # The two comparisons this report takes part in have different shapes, and
    # Cohere embed-v4 puts queries and documents in different subspaces:
    #
    #   classification   report -> DOMAIN description.  Different kinds of text,
    #                    a short complaint searching a topic description. That is
    #                    retrieval, so the report is the QUERY. Not stored.
    #   duplicate check  report -> other REPORTS. The same kind of text on both
    #                    sides, which is a symmetric similarity task, so both
    #                    sides are DOCUMENTS. This is the one that is stored.
    #
    # SAID OUT LOUD BECAUSE IT TOUCHES A STATED RULE. CLAUDE.md warns that
    # "search_document on both sides produces meaningless numbers that still look
    # like scores". That warning is about query->document RETRIEVAL between
    # different kinds of object — challenge vs capability profile, gaps vs
    # partner profile — and it stands unchanged for both. Report vs report is
    # like against like, where matching input types is the correct shape.
    # BOTH DIRECTIONS WERE MEASURED RATHER THAN ARGUED, and the measurement
    # supports the rule rather than overturning it:
    #   classification, 8 written probes with a known correct domain
    #       query-side    7/8      document-side  6/8
    #   duplicate check, one real duplicate against three unrelated controls
    #       doc-vs-doc    0.2703 apart   query-vs-doc   0.2537 apart
    # So each comparison keeps the direction its own shape calls for, and the
    # asymmetry rule is unchanged for every query->document case in the project.
    #
    # KNOWN LIMIT, recorded rather than discovered later: "the handpump near the
    # SCHOOL has stopped giving water" classifies as education in BOTH
    # directions. A landmark in the text pulls the topic. The classifier is
    # allowed to be wrong; nothing downstream treats a domain as proof.
    api_key = current_app.config["COHERE_API_KEY"]
    try:
        # Stored: the document-side vector other reports are compared against.
        report.embedding = embed_document(text, api_key)
        decision = classification.classify(
            embed_query(text, api_key), _domain_candidates()
        )
        report.domain_id = decision.domain_id
    except EmbeddingError:
        # Best effort, and the screens say so in words rather than showing a
        # domain nobody computed. Q6: acceptance never depends on this working.
        # No flag is set: an unembedded report makes near_match() return None on
        # its own, so the same path is taken with one fewer thing to keep true.
        pass

    db.session.add(
        EventLog(
            actor_id=report.reporter_id,
            subject_type="report",
            subject_id=report.id,
            verb="reported",
        )
    )
    db.session.commit()

    # A dropped file is carried through the redirect rather than lost. "If a
    # check fails, say so" applies to the person too: they attached proof, it
    # was not kept, and without this they would never know.
    dropped = ",".join(rejected) if rejected else None

    match = duplicates.near_match(report.embedding, _nearby(report))
    if match is None:
        return redirect(
            url_for("citizen.report_detail", report_id=report.id, dropped=dropped)
        )
    return redirect(
        url_for("citizen.confirm_duplicate", report_id=report.id, dropped=dropped)
    )


@bp.route("/report/<int:report_id>/same-problem", methods=["GET", "POST"])
def confirm_duplicate(report_id: int):
    """"Is this the same problem?" — asked of the NEW reporter, at submission.

    Refined 2026-09-01: asked of the person submitting, not of the people who
    reported it before. They are already here, they can see the photograph they
    are being asked to match against, and nobody else is interrupted.

    A "no" is recorded, not discarded. Two distinct things at one place is a
    real finding, and REPORT_LINK_KINDS carries "distinct" to hold it.
    """
    report = _own_report_or_404(report_id)

    # ASKED ONCE PER REPORT. Without this the browser BACK button is enough to
    # reach a 500: the question is recomputed from unchanged data, so it renders
    # again, and the second answer violates the unique constraint on
    # (report_id, matched_report_id) that exists to stop a double-click
    # inflating cluster size. Reproduced before fixing — first answer 302,
    # second answer 500 — and this is demo beat 2.
    already = db.session.scalar(
        select(func.count()).select_from(ReportLink).where(
            ReportLink.report_id == report.id
        )
    )
    if already:
        return redirect(url_for("citizen.report_detail", report_id=report.id))

    match = duplicates.near_match(report.embedding, _nearby(report))
    if match is None:
        return redirect(url_for("citizen.report_detail", report_id=report.id))

    if request.method == "GET":
        return render_template(
            "same_problem.html", report=report, match=match,
            notice=_dropped_notice(),
        )

    # THE ANSWER MUST APPLY TO THE REPORT THEY WERE ACTUALLY SHOWN.
    # near_match() is recomputed here, and between the question being drawn and
    # answered another report can arrive that scores higher — so the recomputed
    # match may be a DIFFERENT report from the one on screen. Reading the id
    # from the form and refusing a mismatch means "yes" can never attach to
    # something the person never saw. Silent if wrong: a corroboration on the
    # wrong problem, which is a credibility input and a promotion signal.
    shown_id = (request.form.get("matched_report_id") or "").strip()
    if not shown_id.isdigit() or int(shown_id) != match.report.id:
        return render_template(
            "same_problem.html",
            report=report,
            match=match,
            notice="Another report came in while you were reading, and it is a "
                   "closer match. Please answer about this one instead.",
        ), 409

    same = request.form.get("answer") == "yes"
    existing = db.session.get(Report, match.report.id)
    if existing is None:
        abort(404)

    db.session.add(
        ReportLink(
            report_id=report.id,
            matched_report_id=existing.id,
            kind="corroborates" if same else "distinct",
        )
    )
    if same:
        # No cluster is created silently (invariant). This one is created
        # because a person just answered a question about it.
        #
        # AND IF THE EARLIER REPORT IS NOT IN A CLUSTER YET, ONE IS MADE HERE.
        # Copying a NULL cluster_id would leave a report marked "clustered" and
        # belonging to no cluster — and since promotion counts cluster MEMBERS,
        # the pattern would never reach PROMOTION_MIN_REPORTS however many
        # people confirmed it. Nothing would error; the challenge would simply
        # never appear.
        if existing.cluster_id is None:
            cluster = Cluster(
                region_id=existing.region_id,
                domain_id=existing.domain_id or report.domain_id,
            )
            db.session.add(cluster)
            db.session.flush()
            existing.cluster_id = cluster.id
            # ONLY promote an untouched report. "resolved" and "recurred" are
            # states a person or an officer put there, and "recurred" IS the
            # strongest promotion signal there is — overwriting either with
            # "clustered" would erase a fact nothing else records.
            if existing.status == "open":
                existing.status = "clustered"
        report.cluster_id = existing.cluster_id
        # THE SAME GUARD AS `existing` ABOVE, which it was missing. "resolved"
        # and "recurred" are facts a person put there, and "recurred" is the
        # strongest promotion signal — reachable here because a report can be
        # resolved by an officer before a similar one arrives and makes the
        # duplicate question appear.
        if report.status == "open":
            report.status = "clustered"
        db.session.add(
            EventLog(
                actor_id=report.reporter_id,
                subject_type="report",
                subject_id=report.id,
                verb="confirmed_same_problem",
            )
        )
        # The person who filed the report being corroborated is told (PS
        # component 7): "someone else has reported the same problem you did".
        notifications.notify(
            {existing.reporter_id},
            verb="report_corroborated",
            subject_type="report",
            subject_id=existing.id,
            actor_id=report.reporter_id,
        )
    try:
        db.session.commit()
    except IntegrityError:
        # Two tabs, or a double submit that raced past the check above. The
        # answer is already recorded, so this is not an error the person needs
        # to see - it is the outcome they asked for.
        db.session.rollback()
        return redirect(url_for("citizen.report_detail", report_id=report.id))

    # The cluster may now meet the promotion bar. promote_if_ready is idempotent
    # and a no-op unless a signal fires — density, or the live report arriving
    # after a repair was marked done. It creates the Challenge, drafts its
    # statement and notifies every reporter in the cluster.
    if same and report.cluster_id is not None:
        cluster = db.session.get(Cluster, report.cluster_id)
        if cluster is not None:
            promotion_flow.promote_if_ready(
                cluster,
                draft_fn=_draft_challenge,
                cohere_api_key=current_app.config["COHERE_API_KEY"],
                window_days=current_app.config["PROMOTION_WINDOW_DAYS"],
                min_reports=current_app.config["PROMOTION_MIN_REPORTS"],
            )
    return redirect(url_for("citizen.report_detail", report_id=report.id))


# ── Screen 4 · What has been reported, and one report in detail ──────────────

@bp.get("/reports")
def report_list():
    """The public pool. Every accepted report, with a "mine" filter.

    Q6 again: this is the government's product — where to send a repair crew —
    and it exists so that a report which never becomes a challenge is still
    visibly acknowledged, mapped and counted rather than silently going nowhere.
    """
    mine = request.args.get("mine") == "1"
    try:
        limit = min(max(int(request.args.get("limit", 25)), 25), 200)
    except (TypeError, ValueError):
        limit = 25
    query = select(Report).order_by(Report.created_at.desc(), Report.id.desc())
    if mine:
        query = query.where(Report.reporter_id == guards.current_user().id)
    # fetch one extra to know whether a "load more" is warranted
    reports = db.session.scalars(query.limit(limit + 1)).all()
    has_more = len(reports) > limit
    reports = reports[:limit]
    places = _places(reports)
    points = _points(reports)
    return render_template(
        "reports.html",
        reports=reports,
        mine=mine,
        has_more=has_more,
        places=places,
        domains=_domains_by_id(),
        plot=_plot(reports, places),
        points=points,
        tiles=_tiles(),
        # STATED, NEVER IMPLIED. A map that silently omits the reports with no
        # point would read as the whole picture while showing part of it - and
        # the exact spot is optional, so omissions are normal rather than rare.
        located=len(points),
        total=len(reports),
    )


@bp.get("/report/<int:report_id>")
def report_detail(report_id: int):
    report = db.session.get(Report, report_id)
    if report is None:
        abort(404)
    evidence = db.session.scalars(
        select(Evidence).where(
            Evidence.subject_type == "report", Evidence.subject_id == report.id
        )
    ).all()
    # BOTH DIRECTIONS. Links are written new-report -> existing-report, so
    # counting only matched_report_id gave the FIRST report of a cluster all
    # five confirmations and every other member zero. On the demo's live sixth
    # report that reads "Others who confirmed it - 0" immediately after the
    # reporter clicked "yes, this is the same problem", beside "6 of 6".
    # Corroboration is mutual: A confirming B is also B being confirmed by A.
    confirmations = db.session.scalar(
        select(func.count())
        .select_from(ReportLink)
        .where(
            or_(
                ReportLink.matched_report_id == report.id,
                ReportLink.report_id == report.id,
            ),
            ReportLink.kind == "corroborates",
        )
    )
    point = _coordinates(report)
    reporter = db.session.get(User, report.reporter_id)

    # Q6: a report that has not become a challenge must still be told what would
    # make it one. A lone report (no cluster) is acknowledged and counted; a
    # clustered one shows its progress towards the bar or the challenge it raised.
    promotion_status = None
    if report.cluster_id is not None:
        cluster = db.session.get(Cluster, report.cluster_id)
        if cluster is not None:
            promotion_status = promotion_flow.describe(
                cluster,
                window_days=current_app.config["PROMOTION_WINDOW_DAYS"],
                min_reports=current_app.config["PROMOTION_MIN_REPORTS"],
            )

    return render_template(
        "report_detail.html",
        notice=_dropped_notice(),
        report=report,
        evidence=evidence,
        confirmations=confirmations or 0,
        reporter=reporter,
        region=db.session.get(Region, report.region_id) if report.region_id else None,
        domain=db.session.get(Domain, report.domain_id) if report.domain_id else None,
        point=point,
        tiles=_tiles(),
        trust=_credibility(report, evidence, confirmations or 0, reporter),
        promotion_status=promotion_status,
    )


# ── Helpers. Querying and shaping only — no scoring, no similarity. ──────────

def _read_point(form) -> tuple[WKTElement | None, str | None]:
    """The optional exact spot, as (point, error).

    OPTIONAL BY DESIGN. The region is what PS component 1's "geographical
    location" needs and what promotion counts in; this is the extra precision
    that makes a real distance and PostGIS density possible. Leaving it blank
    must never cost someone their report (Q6).

    Both or neither: one coordinate alone is not a location, and silently
    dropping half of what someone entered is worse than saying so.

    NOTE THE ORDER. WKT is POINT(longitude latitude) — X then Y — which is the
    reverse of how every phone, map and person says it. Swapping them puts a
    Greater Noida report in the Indian Ocean, and nothing raises: the row saves,
    the distance is just wrong. Hence the range checks, which catch a swap for
    any latitude above 90.
    """
    lat_raw = (form.get("latitude") or "").strip()
    lng_raw = (form.get("longitude") or "").strip()
    if not lat_raw and not lng_raw:
        return None, None
    if not lat_raw or not lng_raw:
        return None, "Please give both the latitude and the longitude, or leave both blank."
    try:
        lat, lng = float(lat_raw), float(lng_raw)
    except ValueError:
        return None, "The latitude and longitude must be numbers."
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lng <= 180.0):
        return None, "That latitude or longitude is outside the possible range."
    return WKTElement(f"POINT({lng} {lat})", srid=4326), None


def _dropped_notice() -> str | None:
    """Say that a file was refused, naming it, or nothing.

    Read from the query string rather than a session flash: it survives the
    redirect with no server state, and there is nothing to expire or clean up.
    The names came from secure_filename(), and Jinja escapes them on the way
    out, so a crafted filename cannot become markup.
    """
    dropped = (request.args.get("dropped") or "").strip()
    if not dropped:
        return None
    names = [n for n in dropped.split(",") if n][:3]
    if not names:
        return None
    return (
        f"Your report was saved, but {', '.join(names)} was not attached — "
        "that kind of file is not accepted. You can still add a photograph, a "
        "video or a document."
    )


def _credibility(report, evidence, confirmations: int, reporter):
    """The six trust inputs, COUNTED from the rows on this screen.

    Nothing here reads a stored score, and there is nowhere to store one. The
    counts are the same rows the page is already showing — which is the point:
    a reader can check the working against what is in front of them.

    Cluster size counts the whole cluster, not this report alone, because that
    is what the pattern is; a report in no cluster counts as one.
    """
    if report.cluster_id is not None:
        in_cluster = db.session.scalar(
            select(func.count()).select_from(Report).where(
                Report.cluster_id == report.cluster_id
            )
        )
    else:
        in_cluster = 1

    # The officer's tick is the one input that IS an attestation: a person did
    # it, and no count can stand in for that.
    # THE PAIR MUST MATCH TOGETHER. subject_type/subject_id is a plain
    # polymorphic pair, and testing them independently — type IN (report,
    # cluster) AND id == one number — matches the WRONG object both ways: a
    # report in cluster 3 counted an officer's tick written on REPORT 3, and a
    # genuine per-report tick became invisible once the report joined a cluster
    # because the `or` short-circuited to the cluster id. One fabricates an
    # inspection that never happened and adds 0.20 weight; the other silently
    # drops one that did.
    officer_on = or_(
        and_(Attestation.subject_type == "report",
             Attestation.subject_id == report.id),
        and_(Attestation.subject_type == "cluster",
             Attestation.subject_id == report.cluster_id)
        if report.cluster_id is not None else false(),
    )
    officer = db.session.scalar(
        select(func.count()).select_from(Attestation).where(
            officer_on,
            Attestation.source_kind == "officer",
            Attestation.value.isnot(None),
        )
    )

    return credibility.assess(
        report_count=in_cluster or 1,
        organisation_type=(reporter.organisation_type if reporter else None),
        evidence_count=len(evidence),
        confirmation_count=confirmations,
        officer_attested=bool(officer),
        weights=current_app.config["CREDIBILITY_WEIGHTS"],
        submitter_weights=current_app.config["SUBMITTER_WEIGHTS"],
        promotion_min_reports=current_app.config["PROMOTION_MIN_REPORTS"],
        evidence_for_full_mark=current_app.config["EVIDENCE_FOR_FULL_MARK"],
        confirmations_for_full_mark=current_app.config["CONFIRMATIONS_FOR_FULL_MARK"],
    )


def _tiles() -> dict[str, str]:
    """Which tile source the map draws from, and its attribution.

    MapTiler when a key is configured, OpenStreetMap when it is not. BOTH are
    real, working answers — an absent key is a supported state, not a broken
    one, so the map works on a fresh clone with nothing set up.

    Attribution is not decoration and is not optional: both providers require it
    and both are built on OpenStreetMap data contributed by people.
    """
    key = current_app.config.get("MAPTILER_KEY")
    if key:
        return {
            "url": f"https://api.maptiler.com/maps/streets-v2/{{z}}/{{x}}/{{y}}.png?key={key}",
            "attribution": (
                '&copy; <a href="https://www.maptiler.com/copyright/">MapTiler</a> '
                '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            ),
            "source": "MapTiler",
        }
    return {
        "url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        "attribution": (
            '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        ),
        "source": "OpenStreetMap",
    }


def _reports_centre() -> tuple[float, float] | None:
    """Where the picker opens when there is no pin yet.

    The centroid of every report that HAS a point — derived from real rows, not
    a hardcoded city, so pointing the seed at Jharkhand moves the map with it.
    ONE query: doing this per region cost twenty-five on every page load.

    Returns None rather than a guess when nothing has a point. A map opening on
    the wrong town is worse than a form with no map, because it invites someone
    to drop a pin somewhere plausible and wrong.
    """
    row = db.session.execute(
        db.text(
            "select ST_Y(c), ST_X(c) from ("
            "  select ST_Centroid(ST_Collect(location::geometry)) as c"
            "  from reports where location is not null"
            ") p"
        )
    ).one_or_none()
    if row is None or row[0] is None:
        return None
    return (row[0], row[1])


def _coordinates(report: Report) -> tuple[float, float] | None:
    """Read a stored point back as (latitude, longitude), or None.

    Cast to geometry first: ST_X/ST_Y are geometry functions, and the column is
    geography — which is the right type for distance in metres but has no X/Y.
    """
    if report.location is None:
        return None
    lat, lng = db.session.execute(
        db.text(
            "select ST_Y(location::geometry), ST_X(location::geometry) "
            "from reports where id = :i"
        ),
        {"i": report.id},
    ).one()
    return (lat, lng)


def _form_context() -> dict:
    """Regions offered at the level promotion actually counts in.

    PROMOTION_REGION_LEVEL exists in BOTH region trees, so this select is what
    keeps the Jharkhand swap a configuration change rather than a rewrite.
    """
    level = current_app.config["PROMOTION_REGION_LEVEL"]
    regions = db.session.scalars(
        select(Region).where(Region.level == level).order_by(Region.name)
    ).all()
    return {
        "regions": regions,
        "languages": LANGUAGES,
        "tiles": _tiles(),
        "centre": _reports_centre(),
    }


def _domain_candidates() -> list[Candidate]:
    rows = db.session.scalars(
        select(Domain).where(Domain.embedding.isnot(None))
    ).all()
    return [
        Candidate(
            id=d.id, group_id=d.id, label=d.name, level="domain",
            detail="", embedding=d.embedding,
        )
        for d in rows
    ]


def _nearby(report: Report) -> list[duplicates.NearbyReport]:
    """Other reports in the same place, newest first, with photo and distance.

    THE REGION IS THE FILTER, NOT THE DISTANCE. Selecting on region_id means a
    report with no coordinates is still compared — and most will have none,
    because the exact spot is optional. Filtering on a PostGIS radius instead
    would silently exclude every report anyone submitted without sharing their
    location, which is the majority and exactly the people the platform is for.

    The distance is then computed ONLY where both ends have a point, and stays
    None otherwise. ST_Distance on geography returns METRES, which is why the
    column is geography rather than geometry.
    """
    if report.region_id is None:
        return []
    # ST_Distance is computed in the database rather than in Python: the
    # geography maths is spherical, and re-implementing it here would be a
    # second, subtly different answer to a question Postgres already answers.
    #
    # No branch for "this report has no point" — MEASURED: ST_Distance with a
    # NULL operand already returns NULL, so Postgres handles it and a Python
    # guard would only be a second place for the two to disagree.
    rows = db.session.execute(
        select(
            Report,
            func.ST_Distance(Report.location, report.location).label("metres"),
        )
        .where(
            Report.region_id == report.region_id,
            Report.id != report.id,
            Report.embedding.isnot(None),
        )
        .order_by(Report.created_at.desc(), Report.id.desc())
        # ponytail: newest 50, not most-similar 50 — swap the ORDER BY for
        # `embedding <=> :new` (pgvector, already installed) when a block can
        # hold more than 50 reports. Today the busiest holds six.
        #
        # THE CEILING, NAMED BECAUSE IT IS SILENT: past 50 reports in one block,
        # an older report that IS the true duplicate can never be offered, and
        # the reporter is sent onward as though nothing similar existed. It does
        # not error and nothing counts the misses.
        .limit(50)
    ).all()
    photos = _photo_paths([r.id for r, _ in rows])
    return [
        duplicates.NearbyReport(
            id=r.id,
            raw_text=r.raw_text,
            photo_path=photos.get(r.id),
            embedding=r.embedding,
            metres_away=metres,
        )
        for r, metres in rows
    ]


def _photo_paths(report_ids: list[int]) -> dict[int, str]:
    if not report_ids:
        return {}
    rows = db.session.scalars(
        select(Evidence).where(
            Evidence.subject_type == "report",
            Evidence.subject_id.in_(report_ids),
            Evidence.kind == "photo",
        )
    ).all()
    return {r.subject_id: r.path for r in rows}


def _places(reports) -> dict[int, Region]:
    ids = {r.region_id for r in reports if r.region_id}
    if not ids:
        return {}
    rows = db.session.scalars(select(Region).where(Region.id.in_(ids))).all()
    return {r.id: r for r in rows}


def _domains_by_id() -> dict[int, Domain]:
    return {d.id: d for d in db.session.scalars(select(Domain)).all()}


def _points(reports) -> list[dict]:
    """Every report that HAS a point, ready for the map.

    THE ISSUES ON THE MAP, at street zoom rather than district zoom — which is
    the correction to decision 54's reasoning. Six reports in one of 49 regions
    is a single dot on a district view and reads as an empty platform; the same
    six at 24.6 metres apart are six pins around one school wall, which is the
    pattern assembling and is the thing worth showing.

    Reports with no point are simply absent, and the screen says how many.
    """
    located = [r for r in reports if r.location is not None]
    if not located:
        return []
    rows = db.session.execute(
        db.text(
            "select id, ST_Y(location::geometry), ST_X(location::geometry) "
            "from reports where id = any(:ids) and location is not null"
        ),
        {"ids": [r.id for r in located]},
    ).fetchall()
    coords = {row[0]: (row[1], row[2]) for row in rows}
    return [
        {
            "id": r.id,
            "lat": coords[r.id][0],
            "lng": coords[r.id][1],
            # Trimmed here rather than in the template: this becomes a popup on
            # a small map, and the full text of six reports would fill it.
            "text": (r.raw_text[:110] + "…") if len(r.raw_text) > 110 else r.raw_text,
            "url": url_for("citizen.report_detail", report_id=r.id),
        }
        for r in located
        if r.id in coords
    ]


def _plot(reports, places) -> list[dict]:
    """Reports grouped by place, largest first — the pattern before the list.

    THIS IS NOT A TILE MAP, and the screen says so rather than implying one. A
    slippy map needs a JavaScript mapping library and a tile server, which is a
    dependency and a network call the stack table does not carry and the ground
    rules say to ask about. Grouping by region is computed from real rows, needs
    nothing, and answers the question the map is for — where is this piling up.
    """
    counts: dict[int, int] = {}
    for report in reports:
        if report.region_id:
            counts[report.region_id] = counts.get(report.region_id, 0) + 1
    if not counts:
        return []
    return [
        {
            "name": places[region_id].name if region_id in places else "Unknown place",
            "count": count,
        }
        for region_id, count in sorted(
            counts.items(), key=lambda kv: (-kv[1], kv[0])
        )
    ]


def _own_report_or_404(report_id: int) -> Report:
    """The duplicate question belongs to the person who just submitted.

    Without this, anyone could open someone else's submission and answer the
    "is this the same problem?" question on their behalf — writing a link row,
    joining a cluster, and moving a credibility input, all under the wrong name.
    """
    report = db.session.get(Report, report_id)
    if report is None:
        abort(404)
    if report.reporter_id != guards.current_user().id:
        abort(403)
    return report


def _save_evidence(report: Report) -> list[str]:
    """Photos, videos and documents. Returns the names of any files REFUSED.

    Filename from us, never from the browser.

    The uploaded name is used ONLY to read the extension. The stored name is a
    fresh uuid4, so a crafted filename cannot pick where the file lands or what
    it overwrites — secure_filename alone still lets a caller choose the name.
    """
    folder = Path(current_app.config["UPLOAD_FOLDER"])
    folder.mkdir(parents=True, exist_ok=True)
    allowed = current_app.config["ALLOWED_UPLOAD_EXTENSIONS"]
    rejected: list[str] = []

    for field, kind in (("photo", "photo"), ("media", "video"), ("document", "document")):
        upload = request.files.get(field)
        if upload is None or not upload.filename:
            continue
        # THE EXTENSION COMES FROM THE RAW FILENAME, NOT FROM
        # secure_filename()'s OUTPUT — because secure_filename strips non-ASCII
        # and takes the extension with it. MEASURED: 'फोटो.jpg' -> 'jpg' ->
        # suffix '' -> refused, and the reporter was told "that kind of file is
        # not accepted" about a perfectly good JPEG. That lands on exactly the
        # Hindi and Hinglish reporters this platform is built for, and evidence
        # is a credibility input, so it also quietly lowered their score.
        #
        # Reading the raw name is safe here: the allow-list below decides what
        # is accepted, and the STORED name is a fresh uuid4, so nothing from
        # the browser ever reaches the filesystem. secure_filename is kept only
        # for what is shown back to the person.
        suffix = Path(upload.filename).suffix.lower().lstrip(".")
        if suffix not in allowed:
            rejected.append(secure_filename(upload.filename) or "that file")
            continue
        stored = f"{uuid.uuid4().hex}.{suffix}"
        upload.save(folder / stored)
        db.session.add(
            Evidence(
                subject_type="report",
                subject_id=report.id,
                kind=kind,
                path=f"uploads/{stored}",
            )
        )
    return rejected
