from __future__ import annotations

import re
from datetime import date, datetime

import pytest

from pipeline_reporting import charts
from pipeline_reporting import funnel as f
from pipeline_reporting.report import (
    MockSender,
    ReportLocked,
    ReportStore,
    html_hash,
    render_weekly_report,
)
from pipeline_reporting.windows import Window

NOV = Window("month", date(2026, 11, 1), date(2026, 11, 30))


@pytest.fixture
def counts(mk, est):
    cs = [mk(str(i), initial_sent=date(2026, 11, 3)) for i in range(10)]
    cs[0].first_reply_on, cs[0].meeting_on = date(2026, 11, 5), date(2026, 11, 9)
    cs[0].proposal_on = date(2026, 11, 12)
    cs[0].estimates = [est(date(2026, 11, 12), 9_000)]
    cs[1].first_reply_on = date(2026, 11, 6)
    cs.append(mk("x", after_action=True))
    return f.count_funnel(cs, NOV)


def _svg_text(svg: str) -> list:
    return re.findall(r">([^<>]+)</text>", svg)


def test_every_number_on_the_chart_matches_its_tile(counts):
    svg = charts.funnel_svg(counts, "month")
    texts = _svg_text(svg)
    tiles = f.tiles_by_key(f.build_tiles(counts, "month"))
    for col in charts.chain_for("month"):
        for key in col:
            assert tiles[key].value in texts
            if tiles[key].rate:
                assert f"{tiles[key].rate} {tiles[key].caption}" in texts


def test_bar_size_is_computed_from_the_count():
    assert charts.bar_height(0, 10) == charts._ZERO_H
    assert charts.bar_height(10, 10) == charts._BAR_MAX_H
    assert charts.bar_height(5, 10) == charts._BAR_MAX_H / 2
    assert charts.bar_height(0.01, 10) == charts._MIN_H


def test_empty_funnel_renders_nothing():
    assert charts.funnel_svg(f.count_funnel([], NOV), "month") == ""
    assert charts.stacked_bar_svg(f.count_funnel([], NOV)) == ""


def test_stacked_bar_spans_full_width_and_skips_zero_segments(counts):
    counts = dict(counts, **{f.SUGGESTED: 1000, f.COHORT_REACHED: 999, f.PENDING: 0,
                             f.AFTER_ACTIONS: 1})
    widths = dict(charts.segment_widths(counts, 900))
    assert f.PENDING not in widths
    assert widths[f.AFTER_ACTIONS] == charts._SEG_MIN_W  # 1 of 1000 (0.9px) still shows
    assert sum(widths.values()) == pytest.approx(900)
    assert "0 in Pending Initial Outreach" in charts.stacked_bar_svg(counts)


def test_preview_is_frozen_and_the_send_uses_the_frozen_copy(counts):
    store, sender = ReportStore(), MockSender()
    html = render_weekly_report("Acme Studio", counts, NOV)
    h = store.freeze_preview("r1", "founder@example.com", "Weekly report", html)
    store.schedule("r1", datetime(2026, 11, 23, 10))
    assert store.send_due(datetime(2026, 11, 23, 9), sender) == []  # not due yet
    assert store.send_due(datetime(2026, 11, 23, 10), sender) == ["r1"]
    assert html_hash(sender.outbox[0]["html"]) == h
    assert store.get("r1")["status"] == "sent"
    with pytest.raises(ReportLocked):
        store.freeze_preview("r1", "founder@example.com", "Weekly report", html)


def test_regenerating_a_scheduled_report_cancels_the_schedule(counts):
    store = ReportStore()
    store.freeze_preview("r1", "founder@example.com", "s", "<p>v1</p>")
    store.schedule("r1", datetime(2026, 11, 23, 10))
    store.freeze_preview("r1", "founder@example.com", "s", "<p>v2</p>")
    row = store.get("r1")
    assert row["status"] == "previewed" and row["send_at"] is None
    assert store.send_due(datetime(2026, 12, 1), MockSender()) == []


def test_cannot_schedule_without_a_preview():
    with pytest.raises(ValueError):
        ReportStore().schedule("missing", datetime(2026, 11, 23, 10))


def test_report_html_contains_tiles_and_both_charts(counts):
    html = render_weekly_report("Acme Studio", counts, NOV)
    assert html.count('class="tile"') == len(f.build_tiles(counts, "month"))
    assert 'aria-label="Pipeline funnel"' in html
    assert 'aria-label="Where suggested contacts went"' in html
