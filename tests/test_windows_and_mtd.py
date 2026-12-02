from __future__ import annotations

from datetime import date

import pytest

from pipeline_reporting import mtd
from pipeline_reporting.models import OutreachSession
from pipeline_reporting.windows import mtd_windows, window_for


def test_week_month_quarter_windows():
    day = date(2026, 11, 20)  # a Friday
    assert window_for("week", day).start == date(2026, 11, 16)
    assert window_for("week", day).end == date(2026, 11, 22)
    assert window_for("month", day).end == date(2026, 11, 30)
    q = window_for("quarter", day)
    assert (q.start, q.end, q.label) == (date(2026, 10, 1), date(2026, 12, 31), "Q4 2026")
    with pytest.raises(ValueError):
        window_for("fortnight", day)


def test_mtd_compares_the_same_days_of_last_month():
    cur, prev = mtd_windows(date(2026, 11, 14))
    assert (cur.start, cur.end) == (date(2026, 11, 1), date(2026, 11, 14))
    assert (prev.start, prev.end) == (date(2026, 10, 1), date(2026, 10, 14))


def test_mtd_baseline_clamps_to_a_shorter_month():
    _, prev = mtd_windows(date(2026, 3, 31))
    assert prev.end == date(2026, 2, 28)


@pytest.mark.parametrize("key,cur,prev,expected", [
    ("rate", 72.0, 70.0, "progressing"),   # higher is better
    ("rate", 70.0, 70.0, "stalling"),      # level is stalling
    ("time", 200.0, 240.0, "progressing"),  # lower is better
    ("added", 25.0, 18.0, "stalling"),
])
def test_verdict_follows_each_measures_good_direction(key, cur, prev, expected):
    assert mtd.verdict(key, cur, prev, 5, 5) == expected


def test_no_verdict_without_data_on_both_sides():
    assert mtd.verdict("rate", 80.0, None, 5, 0) is None
    assert mtd.verdict("rate", 80.0, 70.0, 0, 5) is None


def _m(key, cur, verdict):
    return mtd.Measure(key, cur, 0.0, 5, 5, verdict)


def test_overall_tie_is_progressing_only_if_stalled_measures_meet_their_kpi():
    inside = [_m("rate", 85.0, "stalling"), _m("time", 250.0, "stalling"),
              _m("used", 82.0, "progressing"), _m("added", 15.0, "progressing")]
    assert mtd.overall(inside) == "progressing"
    outside = [_m("rate", 60.0, "stalling")] + inside[1:]
    assert mtd.overall(outside) == "stalling"
    assert mtd.overall([_m("rate", 1.0, None)]) is None


def test_mtd_progress_end_to_end(mk):
    contacts = [mk("a", suggested=date(2026, 11, 3), initial_sent=date(2026, 11, 4)),
                mk("b", suggested=date(2026, 11, 5)),
                mk("c", suggested=date(2026, 10, 3), initial_sent=date(2026, 10, 4)),
                mk("d", suggested=date(2026, 10, 20))]  # outside last month's first 10 days
    sessions = [OutreachSession(date(2026, 11, 4), 180, 80, 10),
                OutreachSession(date(2026, 10, 4), 300, 70, 25)]
    p = mtd.mtd_progress(contacts, sessions, date(2026, 11, 10))
    by = {m.key: m for m in p.measures}
    assert (by["rate"].current, by["rate"].previous) == (50.0, 100.0)
    assert by["rate"].verdict == "stalling" and by["time"].verdict == "progressing"
    assert by["time"].good_move is True
    assert p.overall == "progressing"  # 3 of 4 measures moved the right way
