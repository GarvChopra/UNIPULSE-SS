"""Screens 12 and 13 — matched proposals, and a partner's offers both ways.

THE INDUSTRY INVARIANT, APPLIED HERE: a proposal shown to a partner describes
its team by DISCIPLINE, never by name (decision 7). Nothing binds until the
UNIVERSITY accepts — so this blueprint can create an `open` offer and can let
a partner DECLINE or WITHDRAW one, but never sets state="accepted". That
button belongs on the university side, not built yet.
"""

from __future__ import annotations

from flask import Blueprint, abort, current_app, redirect, render_template, request, url_for
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth import guards
from ..extensions import db
from ..models.accounts import Institution, InstitutionCapability, Partner
from ..models.proposals import Offer, Proposal, Team, TeamMember
from ..services import gaps

bp = Blueprint("industry", __name__, template_folder="templates")

bp.before_request(guards.only("industry_partner"))


@bp.get("/matched")
def matched():
    """Screen 12. Ranked on declared gaps (decision 8) — a proposal's fit for
    THIS partner, not the challenge's domain."""
    me = guards.current_user()
    partner = db.session.get(Partner, me.partner_id) if me.partner_id else None
    if partner is None:
        abort(404)

    rows = [
        gaps.ProposalRow(id=p.id, title=p.title, declared_gaps=p.declared_gaps,
                          embedding=p.embedding)
        for p in db.session.scalars(
            select(Proposal).where(Proposal.embedding.isnot(None))
        ).all()
    ]
    matches = gaps.rank_proposals(
        partner.embedding, rows,
        high=current_app.config["GAPS_HIGH_THRESHOLD"],
        medium=current_app.config["GAPS_MEDIUM_THRESHOLD"],
    )

    # Only a LIVE offer blocks re-offering. withdrawn/declined must not —
    # otherwise a partner who withdrew could never offer on that proposal
    # again, with no way back through the screen.
    already_offered = set(db.session.scalars(
        select(Offer.subject_id).where(Offer.subject_type == "proposal",
                                        Offer.partner_id == partner.id,
                                        Offer.state.in_(("open", "accepted")))
    ).all())

    proposal_ids = [m.matched_id for m in matches]
    proposals = {p.id: p for p in db.session.scalars(
        select(Proposal).where(Proposal.id.in_(proposal_ids))
    ).all()}
    institutions = {i.id: i for i in db.session.scalars(select(Institution)).all()}
    disciplines_by_proposal = _disciplines_for(proposal_ids)

    cards = [
        {
            "match": m,
            "proposal": proposals[m.matched_id],
            "institution": institutions.get(proposals[m.matched_id].institution_id),
            "disciplines": disciplines_by_proposal.get(m.matched_id, []),
            "already_offered": m.matched_id in already_offered,
        }
        for m in matches
    ]

    try:
        limit = min(max(int(request.args.get("limit", 3)), 3), 30)
    except (TypeError, ValueError):
        limit = 3
    has_more = len(cards) > limit
    cards = cards[:limit]

    return render_template("matched.html", partner=partner, cards=cards,
                           has_more=has_more, next_limit=limit + 3)


@bp.post("/matched/<int:proposal_id>/offer")
def make_offer(proposal_id: int):
    """A partner browsing proposals and offering backing (decision 7's second
    direction) — nothing binds until the university accepts this."""
    me = guards.current_user()
    proposal = db.session.get(Proposal, proposal_id)
    if proposal is None or me.partner_id is None:
        abort(404)

    what_offered = (request.form.get("what_offered") or "").strip()
    if not what_offered:
        return redirect(url_for("industry.matched"))

    db.session.add(Offer(
        subject_type="proposal", subject_id=proposal_id, partner_id=me.partner_id,
        direction="partner_offered", what_offered=what_offered, state="open",
    ))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()  # uq_offer_open_once: a double-click raced us here
    return redirect(url_for("industry.matched"))


@bp.get("/offers")
def offers():
    """Screen 13. Both directions (decision 7): offers this partner made, and
    requests a university sent them."""
    me = guards.current_user()
    if me.partner_id is None:
        abort(404)
    rows = db.session.scalars(
        select(Offer).where(Offer.partner_id == me.partner_id)
        .order_by(Offer.created_at.desc())
    ).all()
    return render_template("offers.html", offers=[_describe(o) for o in rows])


@bp.post("/offers/<int:offer_id>/retract")
def retract(offer_id: int):
    """DECLINE an incoming request, or WITHDRAW one's own offer — the two
    words for the same open->closed transition, contextual on direction.
    Never sets "accepted": that is the university's action, not built yet."""
    me = guards.current_user()
    offer = db.session.get(Offer, offer_id)
    if offer is None or offer.partner_id != me.partner_id or offer.state != "open":
        abort(404)
    offer.state = "declined" if offer.direction == "university_requested" else "withdrawn"
    db.session.commit()
    return redirect(url_for("industry.offers"))


# ── helpers ──────────────────────────────────────────────────────────────────

def _disciplines_for(proposal_ids: list[int]) -> dict[int, list[str]]:
    """By DISCIPLINE, never by name (decision 7) — the batched sibling of
    university/routes.py's _strip(), duplicated rather than shared: blueprints
    never import each other (app/__init__.py), and this needs db.session, so
    it cannot live in services/ either (Rule 1 — testable with no database).

    ONE query for every card on the screen, not one team lookup plus one
    discipline lookup per proposal — the N+1 shape university/routes.py's
    board() was already fixed for (slice 4/5), reintroduced here."""
    if not proposal_ids:
        return {}
    rows = db.session.execute(
        select(Team.proposal_id, InstitutionCapability.name)
        .select_from(Team)
        .join(TeamMember, TeamMember.team_id == Team.id)
        .join(InstitutionCapability, InstitutionCapability.id == TeamMember.capability_id)
        .where(Team.proposal_id.in_(proposal_ids))
    ).all()
    out: dict[int, set[str]] = {}
    for proposal_id, name in rows:
        out.setdefault(proposal_id, set()).add(name)
    return {pid: sorted(names) for pid, names in out.items()}


def _describe(offer: Offer) -> dict:
    subject = None
    if offer.subject_type == "proposal":
        p = db.session.get(Proposal, offer.subject_id)
        subject = p.title if p else "a proposal since removed"
    else:
        subject = "a project"  # screen 14 not built yet; no live case exists
    return {"offer": offer, "subject": subject}
