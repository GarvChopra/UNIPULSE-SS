"""promotion_flow — the pure parts. The db-bound parts (promote_if_ready,
describe, reporters_of) are exercised against Neon by the live smoke checks,
per the project rule that database tests do not live in tests/.

Run:  .venv\\Scripts\\python tests\\test_promotion_flow.py

No network, no database, no app, no .env.

_recurred_after_repair decides the STRONGEST promotion signal — a report that
arrives after another in the same cluster was marked repaired. Getting the
timezone handling or the "not itself" check wrong makes it fire never, or always.
"""

from __future__ import annotations

import pathlib
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app import notifications  # noqa: E402
from app.promotion_flow import _aware, _recurred_after_repair  # noqa: E402

NOW = datetime(2026, 9, 4, tzinfo=timezone.utc)


def r(id_, age_days, resolved_age=None):
    return SimpleNamespace(
        id=id_,
        created_at=NOW - timedelta(days=age_days),
        resolved_at=(NOW - timedelta(days=resolved_age)) if resolved_age is not None else None,
    )


def test_a_naive_datetime_is_made_aware_not_left_to_crash_the_subtraction():
    naive = datetime(2026, 1, 1)
    assert _aware(naive).tzinfo is not None
    assert _aware(NOW) is NOW


def test_no_repair_means_no_recurrence():
    assert _recurred_after_repair([r(1, 40), r(2, 30), r(3, 10)]) is False


def test_a_repair_with_nothing_after_it_is_not_recurrence():
    # report 3 was repaired 5 days ago; nothing has come in since.
    assert _recurred_after_repair([r(1, 40), r(2, 30), r(3, 10, resolved_age=5)]) is False


def test_a_report_after_a_repair_is_recurrence():
    # report 2 repaired 20 days ago, report 3 filed 10 days ago -> recurrence.
    assert _recurred_after_repair([r(1, 40), r(2, 30, resolved_age=20), r(3, 10)]) is True


def test_the_repaired_report_does_not_count_as_arriving_after_itself():
    # one report, repaired after it was filed. It must not match against itself.
    assert _recurred_after_repair([r(1, 30, resolved_age=10)]) is False


def test_notification_messages_are_plain_language_for_every_wired_verb():
    for verb in (
        "report_corroborated", "challenge_promoted", "challenge_accepted",
        "proposal_submitted", "pilot_selected", "offer_accepted", "mentor_attested",
    ):
        msg = notifications.message_for(verb)
        assert msg and "_" not in msg and msg[0].isupper()


def main() -> int:
    checks = [
        test_a_naive_datetime_is_made_aware_not_left_to_crash_the_subtraction,
        test_no_repair_means_no_recurrence,
        test_a_repair_with_nothing_after_it_is_not_recurrence,
        test_a_report_after_a_repair_is_recurrence,
        test_the_repaired_report_does_not_count_as_arriving_after_itself,
        test_notification_messages_are_plain_language_for_every_wired_verb,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
