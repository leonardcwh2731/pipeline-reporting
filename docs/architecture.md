# Architecture

```mermaid
flowchart LR
    A[Contacts with dated events<br/>suggested, sent, replied, met,<br/>proposal, closed, estimates] --> B[count_funnel<br/>contacts + window]
    W[Window<br/>week / month / quarter / all time] --> B
    B --> C[(counts dict)]
    C --> D[build_tiles<br/>labels, rates, captions]
    D --> T[Stat tiles]
    D --> F[funnel_svg]
    C --> F
    C --> S[stacked_bar_svg]
    S2[Outreach sessions<br/>time, % kept, % added] --> M[mtd_progress<br/>this month vs same days last month]
    A --> M
    T --> R[render_weekly_report]
    F --> R
    S --> R
    M --> R
    R --> P[freeze_preview<br/>store HTML + hash]
    P --> Q[schedule]
    Q --> X[send_due<br/>sends the stored HTML]
```

## Data flow

1. **Input.** Each contact carries one date per event: suggested, initial send, first and
   second follow-up, first reply, meeting, referral, proposal, closed, plus a list of dated
   estimates. Dates are what make windowing possible; a single "current status" field cannot
   tell you when something happened.
2. **Count.** `count_funnel(contacts, window)` makes one pass and returns a flat dict.
   Sends count by send date. Outcomes count by their own event date. The suggested cohort is
   split three ways (reached / pending / after actions) for the stacked bar.
3. **Format.** `build_tiles(counts, kind)` picks the period's stat set and computes each
   rate with a stated denominator. A zero denominator returns `None`, shown as "—".
4. **Draw.** `funnel_svg` and `stacked_bar_svg` take the same counts dict. Bar sizes are
   computed from counts, and every printed number is read from `build_tiles`, so the chart
   and the tiles share one code path.
5. **Compare.** `mtd_progress` compares this month to date with the same days of last month
   on four measures and gives each a progressing / stalling verdict, plus an overall one.
6. **Report.** `render_weekly_report` assembles tiles, charts and the month-to-date table.
   `ReportStore.freeze_preview` stores the reviewed HTML and its hash; `send_due` sends that
   stored copy at the scheduled time.

## Module map

| Module | Job |
|---|---|
| `models.py` | `Contact`, `Estimate`, `OutreachSession` |
| `windows.py` | Week / month / quarter windows, month-to-date pair |
| `funnel.py` | `count_funnel`, `reply_stage`, `build_tiles`, formatting |
| `charts.py` | `funnel_svg`, `stacked_bar_svg` |
| `mtd.py` | Verdicts, overall rule, `mtd_progress` |
| `report.py` | HTML report, SQLite `ReportStore`, `EmailSender` protocol + `MockSender` |
| `fixtures.py` | Load the synthetic JSON fixtures |
