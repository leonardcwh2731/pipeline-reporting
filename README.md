# Pipeline Reporting: one funnel, one set of numbers, every surface

> Part of Relationship Digest, a system I built and run in production for B2B creative agencies. See the [hub repo](https://github.com/leonardcwh2731/relationship-digest).

![CI](https://github.com/leonardcwh2731/pipeline-reporting/actions/workflows/ci.yml/badge.svg)

## The problem

Agency founders get a list of dormant contacts to reconnect with every weekday. Raw counts
("we sent 40 emails") do not tell them what to scale, fix or stop. Rates need the right
denominators, a mid-month number needs a fair baseline, and the chart and the numbers beside
it must never disagree, or nobody trusts either.

## What this does

- **Counts** the pipeline once per window: Suggested → Reached Out → First / Second Follow-Up
  → Replies → Meetings → Referrals → Proposal → Closed, with opportunity and closed-won value.
- **Explains** every rate with its denominator: replies over contacts reached out *and* over
  emails sent; meetings over reached out *and* over replies; "—" instead of a fake 0%.
- **Credits** each outcome to the week, month or quarter it actually happened in, and says
  when a rate includes outcomes carried in from earlier.
- **Draws** a horizontal funnel and a "where did the suggestions go" bar from the same counts
  dict as the tiles, so the chart cannot show a number the tiles do not.
- **Freezes** the weekly report at preview, so the scheduled email is exactly what was reviewed.

## How it works

```mermaid
%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%
flowchart LR
    A["Contacts and<br/>dated events"] --> B["Count each<br/>stage"]
    W["Pick a week,<br/>month or<br/>quarter"] --> B
    B --> C[("One set of<br/>numbers")]
    C --> T["Stat tiles"]
    C --> F["Funnel chart"]
    T --> F
    C --> S["Bar chart:<br/>where<br/>they went"]
    A --> M["Month so far<br/>vs same days<br/>last month"]
    T --> R["Weekly<br/>report"]
    F --> PNG["Funnel as a<br/>picture for<br/>email"] --> R
    S --> R
    M --> R
    R --> P["Save the<br/>approved<br/>copy"] --> X["Send on<br/>schedule<br/>(Postmark)"]
```

1. **Count each stage.** One pass over contacts produces one set of numbers. Sends count by
   send date; replies, meetings, proposals and closes count by their own date. Each replier is
   credited to the one email that broke the silence, so the three follow-up reply tiles add up
   to unique repliers.
2. **Stat tiles.** Each period shows its own set (a week stops at Meetings; a month adds
   Referrals, Proposal and Opportunity Value; a quarter adds Closed and Closed Won).
3. **Funnel chart and bar chart.** Bar sizes are worked out from the numbers; the numbers
   printed on the chart come from the tiles, so the two always agree.
4. **Month so far vs same days last month.** Compares outreach rate, time per email, share of
   the suggested draft kept, and share of words the client added. Each gets a progressing /
   stalling verdict.
5. **Save the approved copy, then send on schedule.** The weekly report is saved exactly as
   reviewed at preview (Supabase in production, a local database here). A once-a-minute
   scheduler sends that saved copy through Postmark. The funnel is also turned into a picture for email
   programs that cannot show the chart directly.

A month funnel from the synthetic demo data:

![Funnel for one month of synthetic data](docs/img/funnel_month.svg)

![Where suggested contacts went](docs/img/where_suggested_went.svg)

More detail: [docs/architecture.md](docs/architecture.md).

### Where this repo simplifies production

- **One report instead of several surfaces.** In production the tiles and funnel go out in the
  weekly, monthly and quarterly snapshot emails, the month-to-date verdicts live in the
  operator's analysis view, and the weekly key-account report is a separate email. All of them
  are frozen at preview. Here they are combined into one weekly report.
- **Reached Out.** Production counts Reached Out over the period's suggested contacts (from
  each contact's verified outcome stage); this repo counts first sends by send date.
- **Follow-up tiles.** Production's First / Second Follow-Up tiles show follow-ups sent in the
  period, over reached out and over first follow-ups. This repo shows replies at each stage
  over follow-ups sent at that stage (production shows those in a separate reply-attribution
  strip).
- **Zero denominators.** Production's funnel chart prints "—", but its tiles print "0%" so no
  tile is left blank. This repo prints "—" in both.
- **Replies before any recorded send.** Production keeps them in the reply total with no stage;
  this repo leaves them out.
- **After actions** are a yes/no flag here; production uses a classifier of the client's own
  actions (and a fourth part of the bar for one client).

## Results in production

Anonymised client results reported through this funnel:

| Client | Reached out | Replies | Meetings | Value |
|---|---|---|---|---|
| NY video production agency | 371 | 45 (12.1%) | 32 total (8.6%) | $116,649 closed won |
| NY creative studio | 390 | 40 (10.3%) | 17 (4.4%) | $100,000 in proposals |
| Vancouver marketing agency | 107 | 18 (16.8%) | 2 | $17,700 closed won |

Rates are over contacts reached out, the same denominator the tiles use. A test reproduces
each percentage with the library's own `pct` function.

The main lesson: an earlier flow diagram and the stat tiles were computed separately and
disagreed on the same screen. Now both draw from one counts dict.

## Run it in 2 minutes

```bash
pip install -e . && python examples/run_demo.py
```

No keys, no network. Output on the synthetic fixtures (trimmed):

```text
Agency: Northwind Video Co. (fictional)  (160 suggested contacts, synthetic)

WEEK · Week of Nov 16, 2026 (2026-11-16 to 2026-11-22)
  Suggested                 10   
  Reached Out                7   70.0% of suggested  1 bounced
  First Follow-Up            0   0.0% replied of 3 sent
  Second Follow-Up           1   50.0% replied of 2 sent
  Replies                    2   28.6% of reached out (1 from earlier)  16.7% of emails sent
  Meetings                   1   14.3% of reached out  50.0% of replies (1 from earlier)

MONTH · November 2026 (2026-11-01 to 2026-11-30)
  Suggested                 30   
  Reached Out               25   83.3% of suggested  2 bounced
  First Follow-Up            2   14.3% replied of 14 sent
  Second Follow-Up           2   22.2% replied of 9 sent
  Replies                    7   28.0% of reached out  14.6% of emails sent
  Meetings                   8   32.0% of reached out  114.3% of replies (4 from earlier)
  Referrals                  1   12.5% of meetings
  Proposal                   1   12.5% of meetings
  Opportunity Value    $12,000   latest estimate per deal
  reply stages: initial 3 + first follow-up 2 + second follow-up 2 = 7 unique repliers
  suggested split: reached 19 + pending 10 + after actions 1 = 30

QUARTER · Q4 2026 (2026-10-01 to 2026-12-31)
  Suggested                 74   
  Reached Out               63   85.1% of suggested  4 bounced
  First Follow-Up            5   11.9% replied of 42 sent
  Second Follow-Up           2   9.1% replied of 22 sent
  Replies                   12   19.0% of reached out  9.4% of emails sent
  Meetings                   8   12.7% of reached out  66.7% of replies
  Referrals                  1   12.5% of meetings
  Proposal                   1   12.5% of meetings
  Opportunity Value    $12,000   latest estimate per deal
  Closed                     2   200.0% of proposals (2 from earlier)
  Closed Won           $42,500   total closed

MONTH TO DATE · 2026-11-01 to 2026-11-20 vs 2026-10-01 to 2026-10-20
  rate   now    63.3  last month    82.1  -> stalling
  time   now   178.0  last month   216.0  -> progressing
  used   now    76.0  last month    73.5  -> progressing
  added  now    18.2  last month    16.0  -> stalling
  overall -> stalling

WEEKLY REPORT · previewed hash fbc1be68eef9c8bf, sent hash fbc1be68eef9c8bf, match=True, sent=['agency-a:2026-11-16']
  wrote output/weekly_report.html, funnel_month.svg/.png, where_suggested_went.svg
```

The demo also writes `output/weekly_report.html`, the two SVGs and the PNG email copy of the funnel. Regenerate the fixtures with
`python scripts/make_sample_data.py`; run the tests with `pytest`.

## Design decisions

- **One counts dict for tiles and charts.** The chart cannot show a number the tiles do not;
  the cost is that a new view must be added to the counts first.
  ([decisions.md §1](docs/decisions.md#1-one-counts-dict-feeds-every-surface))
- **Outcomes count when they happened.** No reply is dropped for arriving late; the cost is
  that short-window rates can pass 100%, so each such rate says how many came from earlier.
  ([§2](docs/decisions.md#2-outcomes-count-when-they-happened-activity-windowing))
- **The scheduled send is the frozen preview.** What was reviewed is what goes out; a late
  data fix needs a new review. ([§6](docs/decisions.md#6-the-scheduled-send-is-the-frozen-preview))

## What I'd do next

- Add confidence labels to month-to-date verdicts when either side has only a few samples.
- Store a snapshot of each period's counts so a past week can be replayed exactly as it read
  at the time, even after late data corrections.

## Stack

Python 3.9+, hand-written SVG, matplotlib (PNG for email), Postmark (email delivery),
Supabase Postgres in production (SQLite in this repo), pytest, ruff, Faker for fixtures.
The demo and tests use a mock sender and make no network calls.
