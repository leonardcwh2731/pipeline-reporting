from __future__ import annotations

from datetime import date

from pipeline_reporting import funnel as f
from pipeline_reporting.windows import Window, week_of

NOV = Window("month", date(2026, 11, 1), date(2026, 11, 30))


def test_zero_denominator_is_a_dash_not_zero_percent():
    assert f.pct(0, 0) is None
    assert f.fmt_pct(None) == "—"
    tiles = f.tiles_by_key(f.build_tiles(f.count_funnel([], NOV), "month"))
    assert tiles[f.REACHED_OUT].rate == "—"
    assert tiles[f.REPLIES].rate == "—" and tiles[f.REPLIES].rate2 == "—"
    assert tiles[f.PROPOSAL].rate == "—"


def test_a_measured_zero_is_still_zero_percent(mk):
    c = mk(initial_sent=date(2026, 11, 3))
    tiles = f.tiles_by_key(f.build_tiles(f.count_funnel([c], NOV), "month"))
    assert tiles[f.REPLIES].rate == "0.0%"


def test_reply_stage_is_latest_send_on_or_before_first_reply(mk):
    c = mk(initial_sent=date(2026, 10, 1), fu1_sent=date(2026, 10, 15),
           fu2_sent=date(2026, 10, 29), first_reply_on=date(2026, 10, 20))
    assert f.reply_stage(c) == "fu1"


def test_reply_before_any_send_gets_no_stage_and_is_not_counted(mk):
    c = mk(initial_sent=date(2026, 11, 10), first_reply_on=date(2026, 11, 5))
    assert f.reply_stage(c) is None
    assert f.count_funnel([c], NOV)[f.REPLIES] == 0


def test_reply_stage_tiles_are_exclusive_and_sum_to_unique_repliers(mk):
    contacts = [
        mk("a", initial_sent=date(2026, 11, 2), first_reply_on=date(2026, 11, 4)),
        mk("b", initial_sent=date(2026, 10, 20), fu1_sent=date(2026, 11, 3),
           first_reply_on=date(2026, 11, 6)),
        mk("c", initial_sent=date(2026, 10, 6), fu1_sent=date(2026, 10, 20),
           fu2_sent=date(2026, 11, 3), first_reply_on=date(2026, 11, 9)),
        mk("d", initial_sent=date(2026, 11, 2)),
    ]
    c = f.count_funnel(contacts, NOV)
    parts = c[f.REPLIES_INITIAL] + c[f.FIRST_FOLLOWUP] + c[f.SECOND_FOLLOWUP]
    assert (c[f.REPLIES_INITIAL], c[f.FIRST_FOLLOWUP], c[f.SECOND_FOLLOWUP]) == (1, 1, 1)
    assert parts == c[f.REPLIES] == 3


def test_bounce_count_is_always_shown_even_at_zero(mk):
    clean = f.tiles_by_key(f.build_tiles(
        f.count_funnel([mk(initial_sent=date(2026, 11, 2))], NOV), "month"))
    assert clean[f.REACHED_OUT].caption2 == "0 bounced"
    bounced = f.count_funnel([mk(initial_sent=date(2026, 11, 2), bounced=True)], NOV)
    assert bounced[f.REACHED_OUT] == 1  # a bounce is still an attempted reach-out
    assert f.tiles_by_key(f.build_tiles(bounced, "month"))[f.REACHED_OUT].caption2 == \
        "1 bounced"


def test_replies_and_meetings_carry_two_rates(mk):
    contacts = [mk(str(i), initial_sent=date(2026, 11, 2)) for i in range(8)]
    contacts[0].fu1_sent = date(2026, 11, 16)
    contacts[1].first_reply_on = date(2026, 11, 4)
    contacts[1].meeting_on = date(2026, 11, 10)
    contacts[2].first_reply_on = date(2026, 11, 5)
    t = f.tiles_by_key(f.build_tiles(f.count_funnel(contacts, NOV), "month"))
    assert (t[f.REPLIES].rate, t[f.REPLIES].rate2) == ("25.0%", "22.2%")  # 2/8, 2/9 emails
    assert (t[f.MEETINGS].rate, t[f.MEETINGS].rate2) == ("12.5%", "50.0%")  # 1/8, 1/2


def test_outcomes_count_in_the_window_the_event_happened(mk):
    c = mk(suggested=date(2026, 10, 5), initial_sent=date(2026, 10, 6),
           first_reply_on=date(2026, 11, 3))
    oct_ = Window("month", date(2026, 10, 1), date(2026, 10, 31))
    assert f.count_funnel([c], oct_)[f.REPLIES] == 0
    nov = f.count_funnel([c], NOV)
    assert nov[f.REPLIES] == 1 and nov[f.SUGGESTED] == 0 and nov[f.REACHED_OUT] == 0
    assert nov[f.carried(f.REPLIES)] == 1


def test_carried_in_outcomes_are_explained_in_the_caption(mk):
    c = mk(suggested=date(2026, 10, 5), initial_sent=date(2026, 10, 6),
           first_reply_on=date(2026, 10, 25), meeting_on=date(2026, 11, 4))
    t = f.tiles_by_key(f.build_tiles(f.count_funnel([c], NOV), "month"))
    assert t[f.MEETINGS].rate2 == "—"
    assert "(1 from earlier)" in t[f.MEETINGS].caption2


def test_sends_count_by_send_date(mk):
    c = mk(suggested=date(2026, 10, 20), initial_sent=date(2026, 10, 21),
           fu1_sent=date(2026, 11, 4))
    nov = f.count_funnel([c], NOV)
    assert nov[f.REACHED_OUT] == 0 and nov[f.FU1_SENT] == 1 and nov[f.EMAILS_SENT] == 1


def test_opportunity_value_uses_the_latest_estimate_per_deal(mk, est):
    deal = mk(proposal_on=date(2026, 11, 5),
              estimates=[est(date(2026, 11, 5), 20_000), est(date(2026, 11, 12), 17_000)])
    other = mk("b", proposal_on=date(2026, 11, 8), estimates=[est(date(2026, 11, 8), 5_000)])
    c = f.count_funnel([deal, other], NOV)
    assert c[f.OPPORTUNITY] == 22_000  # 17k (revised) + 5k, never 42k


def test_closed_won_sums_closed_deals(mk, est):
    won = mk(closed_on=date(2026, 11, 20), estimates=[est(date(2026, 10, 1), 30_000)])
    q4 = Window("quarter", date(2026, 10, 1), date(2026, 12, 31))
    tiles = f.tiles_by_key(f.build_tiles(f.count_funnel([won], q4), "quarter"))
    assert tiles[f.CLOSED_WON].value == "$30,000"


def test_each_period_reports_further_down_the_funnel():
    keys = {k: [t.key for t in f.build_tiles({}, k)] for k in ("week", "month", "quarter")}
    assert f.REFERRALS not in keys["week"] and f.PROPOSAL not in keys["week"]
    assert f.PROPOSAL in keys["month"] and f.CLOSED not in keys["month"]
    assert keys["quarter"][-2:] == [f.CLOSED, f.CLOSED_WON]


def test_suggested_partition_always_sums_to_suggested(mk):
    contacts = [
        mk("a", initial_sent=date(2026, 11, 3)),
        mk("b", initial_sent=date(2026, 11, 3), after_action=True),  # stays reached out
        mk("c", after_action=True),
        mk("d"),
        mk("e", suggested=date(2026, 10, 1)),  # outside the window
    ]
    c = f.count_funnel(contacts, NOV)
    assert (c[f.COHORT_REACHED], c[f.AFTER_ACTIONS], c[f.PENDING]) == (2, 1, 1)
    assert c[f.COHORT_REACHED] + c[f.AFTER_ACTIONS] + c[f.PENDING] == c[f.SUGGESTED] == 4


def test_all_time_counts_everything(mk):
    c = mk(suggested=date(2025, 3, 1), initial_sent=date(2025, 3, 2),
           first_reply_on=date(2025, 3, 5))
    assert f.count_funnel([c])[f.REPLIES] == 1
    assert f.count_funnel([c], week_of(date(2026, 11, 20)))[f.REPLIES] == 0


def test_production_rates_reproduce_with_the_same_denominators():
    # Anonymised production figures: replies and meetings over contacts reached out.
    assert f.fmt_pct(f.pct(45, 371)) == "12.1%" and f.fmt_pct(f.pct(32, 371)) == "8.6%"
    assert f.fmt_pct(f.pct(40, 390)) == "10.3%" and f.fmt_pct(f.pct(17, 390)) == "4.4%"
    assert f.fmt_pct(f.pct(18, 107)) == "16.8%"
