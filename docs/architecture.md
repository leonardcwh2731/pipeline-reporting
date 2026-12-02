# Architecture

```mermaid
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%
flowchart LR
    A["Contacts and<br/>dated events"] --> B["Count each<br/>stage"]
    W["Week, month,<br/>quarter or<br/>all time"] --> B
    B --> C[("One set of<br/>numbers")]
    C --> D["Labels and<br/>rates"]
    D --> T["Stat tiles"]
    D --> F["Funnel chart"]
    C --> F
    C --> S["Bar chart:<br/>where<br/>they went"]
    S2["Time, % kept<br/>and % added"] --> M["Month so far<br/>vs same days<br/>last month"]
    A --> M
    T --> R["Build the<br/>weekly<br/>report"]
    F --> R
    S --> R
    M --> R
    F --> G["Funnel as a<br/>picture for<br/>email"]
    G --> R
    R --> P["Save the<br/>approved<br/>copy"]
    P --> Q["Schedule<br/>the send"]
    Q --> X["Send saved<br/>copy<br/>(Postmark)"]
```

## Data flow

1. **Contacts and dated events.** Each contact carries one date per event: suggested, first
   send, first and second follow-up, first reply, meeting, referral, proposal, closed, plus a
   list of dated estimates. Dates are what make windowing possible; a single "current status"
   field cannot tell you when something happened.
2. **Count each stage.** One pass over the contacts for the chosen week, month, quarter or all
   time produces one set of numbers. Sends count by send date. Outcomes count by their own
   event date. The suggested contacts are split three ways (reached, pending, after actions)
   for the bar chart.
3. **Labels and rates.** The period's stat set is picked and each rate is worked out
   with a stated denominator. When there is nothing to divide by, the tile shows "—".
4. **Funnel chart and bar chart.** Both draw from the same set of numbers. Bar sizes come from
   the numbers, and every printed number is read from the tiles, so the charts and the tiles
   always agree.
5. **Month so far vs same days last month.** Compares this month to date with the same days of
   last month on four measures (including writing time, % of the draft kept and % of words
   added) and gives each a progressing / stalling verdict, plus an overall one.
6. **Build the weekly report.** Tiles, charts and the month-to-date table are put together.
   Email programs cannot show the chart directly, so the funnel is also turned into a picture
   from exactly the same drawing.
7. **Save the approved copy, schedule, send.** The reviewed report is saved with a fingerprint
   (Supabase in production, a local database here); a once-a-minute scheduler later sends
   that saved copy through Postmark.

## Module map

| Module | Job |
|---|---|
| `models.py` | `Contact`, `Estimate`, `OutreachSession` |
| `windows.py` | Week / month / quarter windows, month-to-date pair |
| `funnel.py` | `count_funnel`, `reply_stage`, `build_tiles`, formatting |
| `charts.py` | `funnel_svg`, `stacked_bar_svg` |
| `mtd.py` | Verdicts, overall rule, `mtd_progress` |
| `report.py` | HTML report, SQLite `ReportStore`, `EmailSender` protocol + `MockSender` |
| `adapters/postmark.py` | `PostmarkSender`: real Postmark REST call, token from env |
| `adapters/matplotlib_png.py` | Replays the funnel SVG as a PNG for email |
| `fixtures.py` | Load the synthetic JSON fixtures |
