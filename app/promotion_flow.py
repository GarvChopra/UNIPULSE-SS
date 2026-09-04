"""Promotion: a cluster that meets the bar becomes a Challenge on the board.

services/promotion.py decides WHETHER a cluster is a pattern — pure, no db, no
Flask, fully tested. This module ACTS on that decision: it gathers the facts,
and when the verdict says promote it creates the Challenge, drafts the statement
and tells the reporters. That is CRUD with db.session writes, so per decision 3
it sits here, not in services/ — which stays a pure function over pre-fetched
facts.

Not a blueprint, so citizen/routes.py and seed/content.py both import it
without a blueprint importing a blueprint.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from sqlalchemy import select

from . import notifications
from .extensions import db
from .models.challenges import Challenge
from .models.reports import Report
from .models.shared import Domain, Region
from .services import promotion

# draft_fn(report_texts, domain_name, place_name) -> statement string.
DraftFn = Callable[[list[str], str, str], str]


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _recurred_after_repair(reports: list[Report]) -> bool:
    for repaired in [r for r in reports if r.resolved_at is not None]:
        cutoff = _aware(repaired.resolved_at)
        if any(_aware(o.created_at) > cutoff for o in reports if o.id != repaired.id):
            return True
    return False


def challenge_for(cluster_id: int) -> Challenge | None:
    return db.session.scalar(select(Challenge).where(Challenge.cluster_id == cluster_id))


def reporters_of(challenge: Challenge) -> set[int]:
    """Everyone who filed a report in the cluster behind this challenge — the
    audience for "accepted", "proposed" and "piloted" notifications."""
    if challenge.cluster_id is None:
        return set()
    return set(db.session.scalars(
        select(Report.reporter_id).where(Report.cluster_id == challenge.cluster_id)
    ).all())


def _members(cluster_id: int) -> list[Report]:
    return list(db.session.scalars(
        select(Report).where(Report.cluster_id == cluster_id)
    ).all())


def _verdict(cluster, members, *, now, window_days, min_reports):
    moments = [_aware(r.created_at) for r in members]
    in_window = sum(1 for m in moments if promotion.within_window(m, now, window_days))
    domains_here = set(db.session.scalars(
        select(Report.domain_id).where(
            Report.region_id == cluster.region_id, Report.domain_id.isnot(None)
        )
    ).all())
    verdict = promotion.assess(
        reports_in_window=in_window,
        recurred_after_repair=_recurred_after_repair(members),
        season_cycles=promotion.season_cycles_in(moments),
        other_domains_here=len(domains_here - {cluster.domain_id}),
        human_flagged=any(r.status == "recurred" for r in members),
        min_reports=min_reports,
        window_days=window_days,
    )
    return verdict, in_window


def describe(cluster, *, window_days: int, min_reports: int, now: datetime | None = None) -> dict:
    """What the citizen sees on their report: raised as a challenge, or what
    would make it one (Q6 — transparency instead of a promise)."""
    now = now or datetime.now(timezone.utc)
    challenge = challenge_for(cluster.id)
    if challenge is not None:
        return {
            "raised": True,
            "challenge_id": challenge.id,
            "message": "This has been raised as a challenge for colleges to work on.",
        }
    members = _members(cluster.id)
    verdict, in_window = _verdict(
        cluster, members, now=now, window_days=window_days, min_reports=min_reports
    )
    return {
        "raised": False,
        "challenge_id": None,
        "message": promotion.what_would_promote_it(verdict, in_window, min_reports),
    }


def promote_if_ready(
    cluster,
    *,
    draft_fn: DraftFn,
    cohere_api_key: str,
    window_days: int,
    min_reports: int,
    now: datetime | None = None,
) -> Challenge | None:
    """Create the Challenge if the cluster now qualifies. Idempotent — returns
    None if a Challenge already exists or no signal fired."""
    now = now or datetime.now(timezone.utc)
    if challenge_for(cluster.id) is not None:
        return None
    members = _members(cluster.id)
    verdict, _ = _verdict(
        cluster, members, now=now, window_days=window_days, min_reports=min_reports
    )
    if not verdict.promote:
        return None

    domain = db.session.get(Domain, cluster.domain_id) if cluster.domain_id else None
    place = db.session.get(Region, cluster.region_id) if cluster.region_id else None
    texts = [r.raw_text for r in sorted(members, key=lambda r: _aware(r.created_at))]

    statement = draft_fn(
        texts,
        domain.name if domain else "unclassified",
        place.name if place else "the area",
    )

    challenge = Challenge(
        cluster_id=cluster.id,
        domain_id=cluster.domain_id,
        region_id=cluster.region_id,
        statement=statement,
        is_draft=True,
        visibility_state="open",
    )
    db.session.add(challenge)
    db.session.flush()

    try:
        from .services.embeddings import EmbeddingError, embed_query

        challenge.embedding = embed_query(statement, cohere_api_key)
    except EmbeddingError:
        pass  # rank_institutions() returns [] until it is embedded; the screen says so

    notifications.notify(
        {r.reporter_id for r in members},
        verb="challenge_promoted",
        subject_type="challenge",
        subject_id=challenge.id,
    )
    for r in members:
        if r.status in ("open", "clustered"):
            r.status = "promoted"

    db.session.commit()
    return challenge
