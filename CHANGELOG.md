# Changelog

Lessons from running this reporting in production, anonymised. Dates are when the change
shipped in the private system; this repo is a clean re-implementation.

## 2026-11-04: Freeze the weekly report at preview
Scheduled reports re-rendered at send time, so the email a client received could differ from
the one that had been reviewed. Preview now stores the HTML; the scheduled send uses that copy,
and regenerating a scheduled report cancels the schedule.

## 2026-10-20: Any improvement counts as progressing
Month-to-date verdicts used a tolerance band, so a measure could improve and still read
"stalling" beside a green change. Now any move in the good direction is progressing. Ties are
broken by whether the stalling measures are still inside their targets.

## 2026-10-14: Month to date against the same days of last month
Leadership wanted to know mid-month whether the account was improving. Comparing a partial
month with a full one always looked like a decline, so the baseline became the same days of
the previous month.

## 2026-07-30: Show where the suggested contacts went
The funnel only follows contacts who were emailed, so it could not explain the ones who were
not. Added a 100% stacked bar splitting suggestions into reached out, still pending, and
stopped by the client. A zero part draws no segment but is named.

## 2026-07-27: One stat strip everywhere, bounce count always shown
Empty windows fell back to an older stat strip with different labels. Empty windows now render
the same tiles reading 0. The bounce count beside Reached Out shows "0 bounced" too, so a blank
never has to be guessed at.

## 2026-07-24: Replace the flow diagram with a funnel drawn from the counts
A flow diagram with hand-adjusted node positions and the stat tiles beside it were computed
separately and disagreed. The new funnel is drawn from the same counts dict as the tiles, with
no stored layout.

## 2026-07-23: Count outcomes in the period they happened
Replies from contacts suggested in an earlier period were silently dropped, so some periods
showed zero replies when real replies had arrived. Outcomes now count by their own event date.

## 2026-07-20: Reply-stage attribution and two-denominator rates
The system knew three emails were sent but not which one got the reply. Replies are now
attributed to the stage that broke the silence, the three stage tiles sum to unique repliers,
and Replies and Meetings each show two rates.
