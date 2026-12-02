"""Reporting windows: week, month, quarter, and month-to-date with a fair baseline."""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional, Tuple

PERIOD_KINDS = ("week", "month", "quarter")


@dataclass(frozen=True)
class Window:
    """An inclusive date range with the period kind it was built for."""

    kind: str
    start: date
    end: date

    def contains(self, day: Optional[date]) -> bool:
        """True when `day` falls inside the window. A missing date is never inside."""
        return day is not None and self.start <= day <= self.end

    @property
    def label(self) -> str:
        """Short human label, e.g. 'Week of Nov 2, 2026' or 'Q4 2026'."""
        if self.kind == "week":
            return f"Week of {self.start:%b} {self.start.day}, {self.start.year}"
        if self.kind == "month":
            return f"{self.start:%B %Y}"
        if self.kind == "quarter":
            return f"Q{(self.start.month - 1) // 3 + 1} {self.start.year}"
        return f"{self.start.isoformat()} to {self.end.isoformat()}"


def week_of(day: date) -> Window:
    """The Monday-to-Sunday week containing `day`."""
    start = day - timedelta(days=day.weekday())
    return Window("week", start, start + timedelta(days=6))


def month_of(day: date) -> Window:
    """The calendar month containing `day`."""
    last = calendar.monthrange(day.year, day.month)[1]
    return Window("month", day.replace(day=1), day.replace(day=last))


def quarter_of(day: date) -> Window:
    """The calendar quarter containing `day`."""
    first_month = (day.month - 1) // 3 * 3 + 1
    start = date(day.year, first_month, 1)
    end_month = first_month + 2
    end = date(day.year, end_month, calendar.monthrange(day.year, end_month)[1])
    return Window("quarter", start, end)


def window_for(kind: str, day: date) -> Window:
    """Resolve a period kind ('week' | 'month' | 'quarter') to the window containing `day`."""
    if kind == "week":
        return week_of(day)
    if kind == "month":
        return month_of(day)
    if kind == "quarter":
        return quarter_of(day)
    raise ValueError(f"unknown period kind: {kind!r}")


def mtd_windows(today: date) -> Tuple[Window, Window]:
    """(this month to date, the same days of last month).

    Comparing Nov 1-14 with all of October would always look like a collapse. Comparing it
    with Oct 1-14 is fair. When last month is shorter (Mar 31 vs Feb), the baseline is clamped
    to last month's final day.
    """
    current = Window("mtd", today.replace(day=1), today)
    prev_last = today.replace(day=1) - timedelta(days=1)
    prev_end_day = min(today.day, calendar.monthrange(prev_last.year, prev_last.month)[1])
    previous = Window("mtd", prev_last.replace(day=1), prev_last.replace(day=prev_end_day))
    return current, previous
