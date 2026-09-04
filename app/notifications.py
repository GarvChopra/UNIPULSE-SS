"""In-app notifications (PS component 7). One event, fanned out to many people.

"The reporting citizen is told at every step — merged, promoted, accepted,
proposed, piloted. If ten people reported it, all ten are told." In-app only in
the MVP (decision 19); a channel adapter for WhatsApp/SMS is a later file.

Not a blueprint — routes, the promotion flow and the seeder all call notify().

IDEMPOTENT. Re-running a fan-out (a retry, a re-seed) never tells anyone twice:
before writing, it checks for a notification the person already has for the same
(verb, subject). One EventLog row backs each fan-out; Notification carries the
per-person delivery, deduplicated by uq_notification_once on (user_id, event_id).
"""

from __future__ import annotations

from typing import Iterable

from sqlalchemy import select

from .extensions import db
from .models.shared import EventLog, Notification

# What each verb says on the feed. Plain language, and the citizen ones name the
# reported problem rather than the internal object.
MESSAGES = {
    "report_corroborated": "Someone else has reported the same problem you did.",
    "challenge_promoted": "A problem you reported has been raised as a challenge for colleges to work on.",
    "challenge_accepted": "A college has taken up a challenge you reported.",
    "proposal_submitted": "A college has proposed a solution to a challenge you reported.",
    "pilot_selected": "A solution to a problem you reported has been selected for a pilot.",
    "offer_accepted": "An industry partner's offer of support on your project has been accepted.",
    "mentor_attested": "Your faculty mentor has recorded an assessment of your contribution.",
}


def message_for(verb: str) -> str:
    return MESSAGES.get(verb, verb.replace("_", " "))


def notify(
    user_ids: Iterable[int | None],
    *,
    verb: str,
    subject_type: str,
    subject_id: int,
    actor_id: int | None = None,
) -> int:
    """Tell each user about one event. Returns how many new notifications were written.

    The caller owns the transaction — this adds rows and flushes, never commits.
    """
    recipients = {uid for uid in user_ids if uid is not None}
    if not recipients:
        return 0

    event: EventLog | None = None
    written = 0
    for uid in recipients:
        already = db.session.scalar(
            select(Notification.id)
            .join(EventLog, Notification.event_id == EventLog.id)
            .where(
                Notification.user_id == uid,
                EventLog.subject_type == subject_type,
                EventLog.subject_id == subject_id,
                EventLog.verb == verb,
            )
        )
        if already:
            continue
        if event is None:
            event = EventLog(
                actor_id=actor_id,
                subject_type=subject_type,
                subject_id=subject_id,
                verb=verb,
            )
            db.session.add(event)
            db.session.flush()
        db.session.add(Notification(user_id=uid, event_id=event.id))
        written += 1
    return written


def unread_count(user_id: int) -> int:
    return db.session.scalar(
        select(db.func.count())
        .select_from(Notification)
        .where(Notification.user_id == user_id, Notification.read_at.is_(None))
    ) or 0
