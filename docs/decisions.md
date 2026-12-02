# Design decisions

## 1. One counts dict feeds every surface

**Decision.** `count_funnel` produces one flat dict. Tiles, the funnel chart, the stacked bar
and the weekly report all read it. The chart even takes its printed numbers from
`build_tiles`.

**Why.** In production a flow diagram and the stat tiles beside it were computed by separate
code. They drifted, and the same stage showed two different numbers on one screen.

**Trade-off.** The chart can only show what the tiles can express. Richer flow views (who
moved from which stage to which) are not possible without adding them to the counts first.
That constraint is the point.

## 2. Outcomes count when they happened (activity windowing)

**Decision.** A reply counts in the window its reply date falls in, not the window the
contact was suggested. Sends count by send date.

**Why.** Cohort counting (only look at this period's suggestions) silently dropped every reply
that arrived after the period ended. Weeks showed zero replies when real replies had come in.

**Trade-off.** Stage-to-stage rates can exceed 100% in a short window: a month can hold more
meetings than replies if some meetings came from last month's replies. Rather than hide this
with a cap, each affected rate says how many came from earlier, for example
"114.3% of replies (4 from earlier)". The stacked bar stays cohort-based, and its subtitle says
so.

## 3. Denominators are chosen per question, and zero means "no rate"

**Decision.** Replies are shown over contacts reached out **and** over total emails sent.
Meetings are shown over reached out **and** over replies. Follow-up replies are over
follow-ups sent at that stage. A zero denominator renders "—", never "0%". (Production's
funnel chart does the same; its tiles print "0%" instead so no tile is left blank.)

**Why.** "Replies ÷ reached out" tells you how good the targeting is. "Replies ÷ emails sent"
tells you what each extra follow-up buys. They answer different questions. "0%" on a stage
with no attempts reads as a measured failure, which is false.

**Trade-off.** More numbers per tile. Each extra rate carries a caption naming its
denominator so it stays readable.

## 4. Each replier lands in exactly one follow-up tile

**Decision.** A reply is attributed to the latest send on or before the first reply. Initial,
first and second follow-up reply counts are mutually exclusive and sum to unique repliers.
A reply dated before every recorded send gets no stage. This repo leaves it out; production
still counts it in the reply total, just not in a stage tile.

**Why.** Adding up per-stage reply counts that overlap overstates replies. Attributing to the
first reply (not the latest) credits the email that broke the silence.

**Trade-off.** A contact who replied to the initial email and later to a follow-up only counts
for the initial one. That is the intended reading.

## 5. Month to date compares with the same days of last month

**Decision.** Nov 1–14 is compared with Oct 1–14 (clamped to the last day of a short month).
Any move in the measure's good direction is "progressing"; level or worse is "stalling".
A tie in the overall vote is "progressing" only if every stalling measure is still inside its
target.

**Why.** Comparing a partial month with a full one always looks like a collapse. An earlier
tolerance band ("must improve by 5 points") showed "stalling" next to a green, improving
number, which confused readers.

**Trade-off.** Small samples can flip a verdict. The minimum sample is 1 on each side (the
production value); a higher minimum trades responsiveness for stability.

## 6. The scheduled send is the frozen preview

**Decision.** Preview stores the rendered HTML and its hash. The scheduled job sends that
stored HTML. Regenerating a scheduled report cancels its schedule, and a sent report is locked.

**Why.** Re-rendering at send time picks up data that changed overnight, so the copy a client
receives can differ from the copy that was reviewed.

**Trade-off.** A late data correction does not reach a scheduled report unless someone
regenerates and reschedules it. That is deliberate: nothing changes without a fresh review.
