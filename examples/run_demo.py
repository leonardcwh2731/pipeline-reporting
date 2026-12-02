"""End-to-end demo on synthetic fixtures. No API keys, no network.

1. Count the funnel for one agency, for a week, a month and a quarter.
2. Print the tiles (the same numbers the charts draw).
3. Compare month-to-date with the same days of last month.
4. Render the weekly report to HTML, freeze it at preview, schedule it, send it with a
   mock sender, and prove the sent copy matches the reviewed copy.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from pipeline_reporting import charts
from pipeline_reporting import funnel as f
from pipeline_reporting.fixtures import load_agencies
from pipeline_reporting.mtd import mtd_progress
from pipeline_reporting.report import MockSender, ReportStore, html_hash, render_weekly_report
from pipeline_reporting.windows import window_for

ROOT = Path(__file__).resolve().parent.parent
TODAY = date(2026, 11, 20)


def _print_tiles(title: str, tiles) -> None:
    print(f"\n{title}")
    for t in tiles:
        rates = "  ".join(x for x in (f"{t.rate} {t.caption}".strip(),
                                      f"{t.rate2} {t.caption2}".strip()) if x)
        print(f"  {t.label:<18}{t.value:>10}   {rates}")


def main() -> None:
    agencies = load_agencies(ROOT / "data" / "sample" / "agencies.json")
    agency = agencies["agency-a"]
    print(f"Agency: {agency['name']}  ({len(agency['contacts'])} suggested contacts, "
          f"synthetic)")

    month_counts: dict = {}
    for kind in ("week", "month", "quarter"):
        win = window_for(kind, TODAY)
        counts = f.count_funnel(agency["contacts"], win)
        _print_tiles(f"{kind.upper()} · {win.label} ({win.start} to {win.end})",
                     f.build_tiles(counts, kind))
        if kind == "month":
            month_counts = counts
            stages = (counts[f.REPLIES_INITIAL], counts[f.FIRST_FOLLOWUP],
                      counts[f.SECOND_FOLLOWUP])
            print(f"  reply stages: initial {int(stages[0])} + first follow-up "
                  f"{int(stages[1])} + second follow-up {int(stages[2])} = "
                  f"{int(sum(stages))} unique repliers")
            print(f"  suggested split: reached {int(counts[f.COHORT_REACHED])} + pending "
                  f"{int(counts[f.PENDING])} + after actions {int(counts[f.AFTER_ACTIONS])} "
                  f"= {int(counts[f.SUGGESTED])}")

    progress = mtd_progress(agency["contacts"], agency["sessions"], TODAY)
    print(f"\nMONTH TO DATE · {progress.current.start} to {progress.current.end} vs "
          f"{progress.previous.start} to {progress.previous.end}")
    for m in progress.measures:
        cur = "—" if m.current is None else f"{m.current:.1f}"
        prev = "—" if m.previous is None else f"{m.previous:.1f}"
        print(f"  {m.key:<6} now {cur:>7}  last month {prev:>7}  -> {m.verdict}")
    print(f"  overall -> {progress.overall}")

    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    (out / "funnel_month.svg").write_text(charts.funnel_svg(month_counts, "month"))
    (out / "where_suggested_went.svg").write_text(charts.stacked_bar_svg(month_counts))
    try:  # the email copy: the same SVG rasterised with matplotlib (optional dependency)
        from pipeline_reporting.adapters.matplotlib_png import svg_to_png

        svg_to_png(charts.funnel_svg(month_counts, "month"), str(out / "funnel_month.png"))
    except ImportError:
        pass

    week = window_for("week", TODAY)
    week_counts = f.count_funnel(agency["contacts"], week)
    html = render_weekly_report(agency["name"], week_counts, week, progress)
    store = ReportStore()
    reviewed = store.freeze_preview("agency-a:2026-11-16", "founder@example.com",
                                    f"Weekly pipeline report · {week.label}", html)
    store.schedule("agency-a:2026-11-16", datetime(2026, 11, 23, 10, 0))
    sender = MockSender()  # production: adapters.postmark.PostmarkSender
    sent_ids = store.send_due(datetime(2026, 11, 23, 10, 0), sender)
    sent_hash = html_hash(sender.outbox[0]["html"])
    (out / "weekly_report.html").write_text(html)
    print(f"\nWEEKLY REPORT · previewed hash {reviewed}, sent hash {sent_hash}, "
          f"match={reviewed == sent_hash}, sent={sent_ids}")
    print(f"  wrote {out.relative_to(ROOT)}/weekly_report.html, funnel_month.svg/.png, "
          f"where_suggested_went.svg")


if __name__ == "__main__":
    main()
