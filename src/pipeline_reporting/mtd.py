"""Month-to-date vs the same days of last month, with a progressing / stalling verdict.

Four measures of how well the client is working the suggestions:
- rate:  outreach rate, contacts reached out ÷ contacts suggested (higher is better)
- time:  median seconds spent writing each outreach email (lower is better)
- used:  average share of our suggested draft the client kept (higher is better)
- added: average share of the sent email the client wrote themselves (lower is better)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from statistics import mean, median
from typing import Dict, Iterable, List, Optional

from .models import Contact, OutreachSession
from .windows import Window, mtd_windows

PROGRESSING = "progressing"
STALLING = "stalling"

# +1: a higher value is better; -1: a lower value is better.
DIRECTION = {"rate": 1, "time": -1, "used": 1, "added": -1}

# production values: the targets each measure should stay within
KPI = {"rate": lambda v: v >= 80, "time": lambda v: v <= 300,
       "used": lambda v: v >= 80, "added": lambda v: v <= 20}

MIN_SAMPLE = 1  # production value: samples needed on BOTH sides before judging


@dataclass(frozen=True)
class Measure:
    """One measure for both windows plus its verdict."""

    key: str
    current: Optional[float]
    previous: Optional[float]
    n_current: int
    n_previous: int
    verdict: Optional[str]

    @property
    def delta(self) -> Optional[float]:
        """current - previous, or None when either side is missing."""
        if self.current is None or self.previous is None:
            return None
        return self.current - self.previous

    @property
    def good_move(self) -> Optional[bool]:
        """True when the change went the measure's good way."""
        d = self.delta
        return None if d is None else d * DIRECTION[self.key] > 0


def verdict(key: str, current: Optional[float], previous: Optional[float],
            n_current: int, n_previous: int) -> Optional[str]:
    """'progressing' for ANY move the good way; level or worse is 'stalling'.

    Returns None (not enough data) when either side has no value or too few samples, so a
    new client is never told they are stalling against a month they did not exist in.
    """
    if current is None or previous is None:
        return None
    if n_current < MIN_SAMPLE or n_previous < MIN_SAMPLE:
        return None
    return PROGRESSING if (current - previous) * DIRECTION[key] > 0 else STALLING


def overall(measures: List[Measure]) -> Optional[str]:
    """Majority of the verdicts. A tie is progressing only if every stalling measure is
    still inside its KPI this month; otherwise stalling."""
    votes = [m.verdict for m in measures if m.verdict]
    if not votes:
        return None
    up = votes.count(PROGRESSING)
    down = len(votes) - up
    if up != down:
        return PROGRESSING if up > down else STALLING
    stalled = [m for m in measures if m.verdict == STALLING]
    ok = all(m.current is not None and KPI[m.key](m.current) for m in stalled)
    return PROGRESSING if ok else STALLING


def _rate(contacts: Iterable[Contact], win: Window):
    """Suggested in the window, and how many of those were reached out to by its end."""
    cohort = [c for c in contacts if win.contains(c.suggested_on)]
    reached = sum(1 for c in cohort if c.initial_sent is not None and c.initial_sent <= win.end)
    return (100.0 * reached / len(cohort) if cohort else None), len(cohort)


def _session_stats(sessions: Iterable[OutreachSession], win: Window) -> Dict[str, tuple]:
    rows = [s for s in sessions if win.contains(s.sent_on)]
    secs = [s.seconds for s in rows if s.seconds is not None]
    kept = [s.kept_pct for s in rows if s.kept_pct is not None]
    added = [s.added_pct for s in rows if s.added_pct is not None]
    return {
        "time": (median(secs) if secs else None, len(secs)),
        "used": (mean(kept) if kept else None, len(kept)),
        "added": (mean(added) if added else None, len(added)),
    }


@dataclass(frozen=True)
class MtdProgress:
    """Both windows, the four measures and the overall verdict."""

    current: Window
    previous: Window
    measures: List[Measure]
    overall: Optional[str]


def mtd_progress(contacts: List[Contact], sessions: List[OutreachSession],
                 today: date) -> MtdProgress:
    """Compare this month to date against the same days of last month."""
    cur, prev = mtd_windows(today)
    rc, nrc = _rate(contacts, cur)
    rp, nrp = _rate(contacts, prev)
    sc, sp = _session_stats(sessions, cur), _session_stats(sessions, prev)
    values = {"rate": ((rc, nrc), (rp, nrp))}
    for key in ("time", "used", "added"):
        values[key] = (sc[key], sp[key])
    measures = []
    for key in ("rate", "time", "used", "added"):
        (c, nc), (p, np_) = values[key]
        measures.append(Measure(key, c, p, nc, np_, verdict(key, c, p, nc, np_)))
    return MtdProgress(cur, prev, measures, overall(measures))
