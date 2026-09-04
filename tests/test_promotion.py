"""Promotion's checks — when a pile of complaints becomes a research question.

Run:  .venv\\Scripts\\python tests\\test_promotion.py

No network, no database, no app, no .env.

EVERY FAILURE HERE IS SILENT. A signal that never fires means a pattern quietly
never reaches a university and nobody is told why. A signal that fires too
easily fills the board with grievances, which is the thing Q6's "no separate
grievance track" depends on promotion to prevent.
"""

from __future__ import annotations

import pathlib
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.config import Config  # noqa: E402
from app.services import promotion  # noqa: E402


def verdict(**kwargs):
    defaults = dict(
        reports_in_window=1,
        recurred_after_repair=False,
        season_cycles=1,
        other_domains_here=0,
        human_flagged=False,
        min_reports=Config.PROMOTION_MIN_REPORTS,
        window_days=Config.PROMOTION_WINDOW_DAYS,
    )
    defaults.update(kwargs)
    return promotion.assess(**defaults)


def test_a_single_report_is_never_promoted_but_is_never_refused_either():
    """Q6: every report is accepted; a single one simply never reaches a
    university on its own. The board is protected by promotion, not by
    turning people away at the door."""
    v = verdict()
    assert v.promote is False
    assert len(v.signals) == 5, "the working is shown even when nothing fired"


def test_recurrence_after_a_repair_promotes_on_its_own():
    """THE GOVERNING IDEA: a systemic fault is a fault that survives its own
    repair. One report after a repair is conclusive — requiring density
    alongside it would mean a fault nobody else happened to report is never
    raised."""
    v = verdict(reports_in_window=2, recurred_after_repair=True)
    assert v.promote
    assert v.fired[0].key == promotion.SIGNAL_RECURRENCE, "recurrence must lead"


def test_density_alone_promotes_at_the_configured_threshold():
    assert verdict(reports_in_window=Config.PROMOTION_MIN_REPORTS).promote
    assert not verdict(reports_in_window=Config.PROMOTION_MIN_REPORTS - 1).promote


def test_a_person_saying_so_is_a_signal_in_its_own_right():
    """The explicit-user-action half of the no-silent-clustering invariant, and
    the path that catches what the machine misses — including the cross-language
    duplicates ASK_ABOVE is measured to miss."""
    assert verdict(human_flagged=True).promote


def test_the_signals_are_alternatives_not_a_checklist():
    """Any one is enough. If this ever became "all of", a real recurrence would
    sit unpromoted waiting for a season it may never see again."""
    for one in ("recurred_after_repair", "human_flagged"):
        assert verdict(**{one: True}).promote, one
    assert verdict(season_cycles=2).promote
    assert verdict(other_domains_here=1,
                   reports_in_window=Config.PROMOTION_MIN_REPORTS).promote


def test_signals_that_did_not_fire_are_kept_not_discarded():
    """A cluster below the line must be able to tell its reporters WHAT WOULD
    change that. Q6 names expectation management as the real risk here."""
    v = verdict(reports_in_window=3)
    assert len(v.signals) == 5
    assert any(not s.fired for s in v.signals)
    assert all(s.detail for s in v.signals), "every signal explains itself"


def test_a_citizen_below_the_line_is_told_what_would_promote_it():
    short_by = 3
    have = Config.PROMOTION_MIN_REPORTS - short_by
    told = promotion.what_would_promote_it(
        verdict(reports_in_window=have), have, Config.PROMOTION_MIN_REPORTS
    )
    # derived from the configured threshold, never hardcoded - this test used to
    # say "3 more report" and would have passed by substring accident, or broken
    # outright, the moment PROMOTION_MIN_REPORTS changed
    assert f"{short_by} more report" in told


def test_a_citizen_at_the_line_is_told_it_was_raised():
    v = verdict(reports_in_window=Config.PROMOTION_MIN_REPORTS)
    told = promotion.what_would_promote_it(
        v, Config.PROMOTION_MIN_REPORTS, Config.PROMOTION_MIN_REPORTS
    )
    assert "raised as a challenge" in told


def test_the_reason_sentence_names_every_signal_that_fired():
    """This sentence goes on the challenge page as why it exists. A challenge
    that cannot say why it was raised is the magic number the integrity rule
    forbids, in prose form."""
    v = verdict(recurred_after_repair=True,
                reports_in_window=Config.PROMOTION_MIN_REPORTS)
    assert "repair" in v.reason and "one place" in v.reason
    assert verdict().reason.startswith("Not raised yet")


def test_seasons_are_indian_not_calendar_quarters():
    """A calendar quarter splits the monsoon across two buckets and the
    seasonality signal would never fire on the problems this platform sees."""
    d = lambda m: datetime(2026, m, 15, tzinfo=timezone.utc)  # noqa: E731
    assert promotion.season_of(d(7)) == "monsoon"
    assert promotion.season_of(d(9)) == "monsoon", "September is still monsoon"
    assert promotion.season_of(d(4)) == "summer"
    assert promotion.season_of(d(1)) == "winter"
    assert promotion.season_of(d(11)) == "post-monsoon"
    # the whole year is covered - a month with no season would drop reports
    assert len({promotion.season_of(d(m)) for m in range(1, 13)}) == 4


def test_co_occurrence_alone_never_promotes_a_lone_report():
    """Any one signal promotes, so a signal with no floor is a hole: one report
    at a place where an unrelated problem was once reported would reach the
    challenge board on its own."""
    assert not verdict(reports_in_window=1, other_domains_here=3).promote
    assert verdict(reports_in_window=Config.PROMOTION_MIN_REPORTS,
                   other_domains_here=3).promote


def test_the_same_season_in_two_years_is_two_cycles_and_two_weeks_is_one():
    """The signal is "comes back in the same season" — which needs the same
    season in DIFFERENT YEARS. Bare season names got this wrong both ways."""
    from datetime import datetime as dt
    utc = timezone.utc
    two_monsoons = [dt(2025, 7, 5, tzinfo=utc), dt(2026, 7, 9, tzinfo=utc)]
    one_burst = [dt(2026, 9, 30, tzinfo=utc), dt(2026, 10, 1, tzinfo=utc)]
    assert promotion.season_cycles_in(two_monsoons) == 2
    assert promotion.season_cycles_in(one_burst) == 2, "different seasons, same year"
    assert promotion.season_cycles_in(
        [dt(2026, 7, 1, tzinfo=utc), dt(2026, 8, 1, tzinfo=utc)]
    ) == 1, "one monsoon is one cycle"


def test_a_future_timestamp_is_not_inside_the_window():
    """With only an upper bound, a bad clock promotes a cluster forever."""
    now = datetime(2026, 9, 3, tzinfo=timezone.utc)
    assert not promotion.within_window(now + timedelta(days=5), now, 90)


def test_the_density_window_excludes_what_is_too_old():
    """Without the window, six reports spread over five years would promote as
    though they were six in a month."""
    now = datetime(2026, 9, 3, tzinfo=timezone.utc)
    assert promotion.within_window(now - timedelta(days=10), now, 90)
    assert not promotion.within_window(now - timedelta(days=200), now, 90)


def main() -> int:
    checks = [
        test_a_single_report_is_never_promoted_but_is_never_refused_either,
        test_recurrence_after_a_repair_promotes_on_its_own,
        test_density_alone_promotes_at_the_configured_threshold,
        test_a_person_saying_so_is_a_signal_in_its_own_right,
        test_the_signals_are_alternatives_not_a_checklist,
        test_signals_that_did_not_fire_are_kept_not_discarded,
        test_a_citizen_below_the_line_is_told_what_would_promote_it,
        test_a_citizen_at_the_line_is_told_it_was_raised,
        test_the_reason_sentence_names_every_signal_that_fired,
        test_seasons_are_indian_not_calendar_quarters,
        test_the_density_window_excludes_what_is_too_old,
        test_co_occurrence_alone_never_promotes_a_lone_report,
        test_the_same_season_in_two_years_is_two_cycles_and_two_weeks_is_one,
        test_a_future_timestamp_is_not_inside_the_window,
    ]
    for check in checks:
        check()
        print(f"  ok   {check.__name__}")
    print(f"\n{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
