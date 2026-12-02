"""The one funnel builder every surface reads: stat tiles, charts and the weekly report.

Two steps, kept separate on purpose:

1. `count_funnel(contacts, window)` tallies raw counts into a plain dict.
2. `build_tiles(counts, kind)` turns that dict into display tiles (value, rates, captions).

The charts in `charts.py` call `build_tiles` on the same dict, so a number on the chart and
the number in the tile beside it are produced by the same code path and cannot disagree.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Dict, Iterable, List, Optional, Sequence

from .models import Contact
from .windows import Window

# ── stat keys ────────────────────────────────────────────────────────────────────────────
SUGGESTED = "suggested"
REACHED_OUT = "reached_out"
FIRST_FOLLOWUP = "first_followup"
SECOND_FOLLOWUP = "second_followup"
REPLIES = "replies"
MEETINGS = "meetings"
REFERRALS = "referrals"
PROPOSAL = "proposal"
OPPORTUNITY = "opportunity_value"
CLOSED = "closed"
CLOSED_WON = "closed_won"

# Supporting counts (not tiles on their own).
BOUNCED = "bounced"
EMAILS_SENT = "emails_sent"
FU1_SENT = "fu1_sent"
FU2_SENT = "fu2_sent"
REPLIES_INITIAL = "replies_initial"
PENDING = "pending"
AFTER_ACTIONS = "after_actions"
COHORT_REACHED = "cohort_reached"


def carried(key: str) -> str:
    """Counts key for outcomes in the window whose previous step happened before it."""
    return f"{key}_carried"

LABEL = {
    SUGGESTED: "Suggested", REACHED_OUT: "Reached Out", FIRST_FOLLOWUP: "First Follow-Up",
    SECOND_FOLLOWUP: "Second Follow-Up", REPLIES: "Replies", MEETINGS: "Meetings",
    REFERRALS: "Referrals", PROPOSAL: "Proposal", OPPORTUNITY: "Opportunity Value",
    CLOSED: "Closed", CLOSED_WON: "Closed Won",
}

# A week is too short for deals to close, so each period reports further down the funnel.
WEEK_STATS = (SUGGESTED, REACHED_OUT, FIRST_FOLLOWUP, SECOND_FOLLOWUP, REPLIES, MEETINGS)
MONTH_STATS = WEEK_STATS + (REFERRALS, PROPOSAL, OPPORTUNITY)
QUARTER_STATS = MONTH_STATS + (CLOSED, CLOSED_WON)
STATS_FOR_PERIOD = {"week": WEEK_STATS, "month": MONTH_STATS, "quarter": QUARTER_STATS,
                    "all_time": QUARTER_STATS}
MONEY_STATS = (OPPORTUNITY, CLOSED_WON)

STAGES = ("initial", "fu1", "fu2")
DASH = "—"


# ── formatting ──────────────────────────────────────────────────────────────────────────
def pct(num: float, den: float) -> Optional[float]:
    """num / den as a percentage, or None when the denominator is zero.

    None is not 0. "0 of 0 replied" has no rate; printing 0% would claim a measured failure.
    """
    if not den:
        return None
    return 100.0 * num / den


def fmt_pct(value: Optional[float]) -> str:
    """'12.1%' or an em-dash when there is no rate."""
    return DASH if value is None else f"{value:.1f}%"


def fmt_money(value: float) -> str:
    """'$116,649' style whole-dollar money."""
    return f"${value:,.0f}"


# ── counting ────────────────────────────────────────────────────────────────────────────
def reply_stage(contact: Contact) -> Optional[str]:
    """The stage whose email broke the silence: the latest send on or before the first reply.

    Returns None when there is no reply, or when the reply predates every recorded send
    (we never invent a stage for it). Each replier lands in exactly one stage, so the stage
    counts are mutually exclusive and sum to the unique-replier total.
    """
    replied = contact.first_reply_on
    if replied is None:
        return None
    stage = None
    for name, sent in contact.sends():
        if sent <= replied:
            stage = name
    return stage


def _in(window: Optional[Window], day: Optional[date]) -> bool:
    if day is None:
        return False
    return True if window is None else window.contains(day)


def count_funnel(contacts: Iterable[Contact], window: Optional[Window] = None) -> Dict[str, float]:
    """Tally the funnel for one window (or all time when `window` is None).

    Activity windowing: every event counts in the window its own date falls in.
    - Suggested: contacts suggested in the window.
    - Sends (reached out, follow-ups, emails sent, bounces): counted by send date.
    - Outcomes (replies, meetings, referrals, proposals, closed): counted by event date, so a
      contact suggested last month who replied this week is this week's reply.
    - Money: the latest estimate of each proposal / closed deal dated in the window.

    The suggested-cohort partition (reached / pending / after actions) is separate: it answers
    "where did this period's suggestions go" and always sums to Suggested.
    """
    contacts = list(contacts)
    c: Dict[str, float] = {k: 0 for k in (
        SUGGESTED, REACHED_OUT, BOUNCED, FU1_SENT, FU2_SENT, EMAILS_SENT, REPLIES,
        REPLIES_INITIAL, FIRST_FOLLOWUP, SECOND_FOLLOWUP, MEETINGS, REFERRALS, PROPOSAL,
        OPPORTUNITY, CLOSED, CLOSED_WON, COHORT_REACHED, PENDING, AFTER_ACTIONS)}
    for key in (REPLIES, MEETINGS, REFERRALS, PROPOSAL, CLOSED):
        c[carried(key)] = 0
    end = window.end if window else None
    start = window.start if window else None

    def before(day: Optional[date]) -> bool:
        return start is not None and day is not None and day < start

    for ct in contacts:
        if _in(window, ct.initial_sent):
            c[REACHED_OUT] += 1
            if ct.bounced:
                c[BOUNCED] += 1
        c[FU1_SENT] += _in(window, ct.fu1_sent)
        c[FU2_SENT] += _in(window, ct.fu2_sent)
        c[EMAILS_SENT] += sum(1 for _, sent in ct.sends() if _in(window, sent))

        stage = reply_stage(ct)
        if stage and _in(window, ct.first_reply_on):
            c[REPLIES] += 1
            c[carried(REPLIES)] += before(dict(ct.sends())[stage])
            key = {"initial": REPLIES_INITIAL, "fu1": FIRST_FOLLOWUP,
                   "fu2": SECOND_FOLLOWUP}[stage]
            c[key] += 1
        if _in(window, ct.meeting_on):
            c[MEETINGS] += 1
            c[carried(MEETINGS)] += before(ct.first_reply_on)
        if _in(window, ct.referral_on):
            c[REFERRALS] += 1
            c[carried(REFERRALS)] += before(ct.meeting_on)
        if _in(window, ct.proposal_on):
            c[PROPOSAL] += 1
            c[carried(PROPOSAL)] += before(ct.meeting_on)
            c[OPPORTUNITY] += ct.latest_estimate() or 0
        if _in(window, ct.closed_on):
            c[CLOSED] += 1
            c[carried(CLOSED)] += before(ct.proposal_on)
            c[CLOSED_WON] += ct.latest_estimate() or 0

        if _in(window, ct.suggested_on):
            c[SUGGESTED] += 1
            reached = ct.initial_sent is not None and (end is None or ct.initial_sent <= end)
            if reached:
                c[COHORT_REACHED] += 1
            elif ct.after_action:
                c[AFTER_ACTIONS] += 1
            else:
                c[PENDING] += 1
    return c


# ── tiles ───────────────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Tile:
    """One stat as every surface shows it."""

    key: str
    label: str
    value: str
    rate: str = ""
    caption: str = ""
    rate2: str = ""
    caption2: str = ""


def _count(v: float) -> str:
    return f"{int(v):,}"


def _cap(text: str, counts: Dict[str, float], key: str) -> str:
    """Append a carried-in note so a rate over 100% explains itself."""
    n = int(counts.get(carried(key), 0))
    return f"{text} ({n} from earlier)" if n else text


def build_tiles(counts: Dict[str, float], kind: str = "week") -> List[Tile]:
    """Turn a counts dict into the ordered tiles for a period kind.

    Denominators (each picked so the rate answers one question):
    - Reached Out ÷ Suggested, with the bounce count beside it (shown even when 0).
    - First Follow-Up replies ÷ first follow-ups sent; Second likewise.
    - Replies ÷ Reached Out and ÷ total emails sent.
    - Meetings ÷ Reached Out and ÷ Replies.
    - Referrals and Proposal ÷ Meetings; Closed ÷ Proposals.
    """
    if kind not in STATS_FOR_PERIOD:
        raise ValueError(f"unknown period kind: {kind!r}")
    g = counts.get
    tiles = []
    for key in STATS_FOR_PERIOD[kind]:
        label = LABEL[key]
        if key == SUGGESTED:
            tiles.append(Tile(key, label, _count(g(key, 0))))
        elif key == REACHED_OUT:
            tiles.append(Tile(key, label, _count(g(key, 0)),
                              fmt_pct(pct(g(key, 0), g(SUGGESTED, 0))), "of suggested",
                              "", f"{int(g(BOUNCED, 0))} bounced"))
        elif key == FIRST_FOLLOWUP:
            tiles.append(Tile(key, label, _count(g(key, 0)),
                              fmt_pct(pct(g(key, 0), g(FU1_SENT, 0))),
                              f"replied of {int(g(FU1_SENT, 0))} sent"))
        elif key == SECOND_FOLLOWUP:
            tiles.append(Tile(key, label, _count(g(key, 0)),
                              fmt_pct(pct(g(key, 0), g(FU2_SENT, 0))),
                              f"replied of {int(g(FU2_SENT, 0))} sent"))
        elif key == REPLIES:
            tiles.append(Tile(key, label, _count(g(key, 0)),
                              fmt_pct(pct(g(key, 0), g(REACHED_OUT, 0))),
                              _cap("of reached out", counts, key),
                              fmt_pct(pct(g(key, 0), g(EMAILS_SENT, 0))), "of emails sent"))
        elif key == MEETINGS:
            tiles.append(Tile(key, label, _count(g(key, 0)),
                              fmt_pct(pct(g(key, 0), g(REACHED_OUT, 0))), "of reached out",
                              fmt_pct(pct(g(key, 0), g(REPLIES, 0))),
                              _cap("of replies", counts, key)))
        elif key in (REFERRALS, PROPOSAL):
            tiles.append(Tile(key, label, _count(g(key, 0)),
                              fmt_pct(pct(g(key, 0), g(MEETINGS, 0))),
                              _cap("of meetings", counts, key)))
        elif key == CLOSED:
            tiles.append(Tile(key, label, _count(g(key, 0)),
                              fmt_pct(pct(g(key, 0), g(PROPOSAL, 0))),
                              _cap("of proposals", counts, key)))
        elif key == OPPORTUNITY:
            tiles.append(Tile(key, label, fmt_money(g(key, 0)), "", "latest estimate per deal"))
        elif key == CLOSED_WON:
            tiles.append(Tile(key, label, fmt_money(g(key, 0)), "", "total closed"))
    return tiles


def tiles_by_key(tiles: Sequence[Tile]) -> Dict[str, Tile]:
    """Index tiles by stat key."""
    return {t.key: t for t in tiles}
