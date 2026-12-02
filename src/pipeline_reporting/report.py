"""The weekly report: render to HTML, freeze at preview, send exactly what was reviewed.

The rule: the email that goes out on Monday is byte-for-byte the copy the operator reviewed.
Re-rendering at send time would pick up data that changed overnight, so the reviewed copy
and the sent copy could differ. Instead, preview stores the HTML and its hash, and the
scheduled send reads that stored copy.

Production keeps these rows in Supabase Postgres and sends with Postmark
(`adapters/postmark.py`) from a once-a-minute scheduler; this repo uses SQLite and a mock sender.
"""
from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from html import escape
from typing import List, Optional, Protocol

from . import charts
from . import funnel as f
from .mtd import MtdProgress
from .windows import Window


def _tile_html(t: f.Tile) -> str:
    rates = ""
    if t.rate or t.caption:
        rates += f'<div class="r">{escape(t.rate)} {escape(t.caption)}</div>'
    if t.rate2 or t.caption2:
        rates += f'<div class="r">{escape(t.rate2)} {escape(t.caption2)}</div>'
    return (f'<div class="tile"><div class="l">{escape(t.label)}</div>'
            f'<div class="v">{escape(t.value)}</div>{rates}</div>')


def _mtd_html(p: MtdProgress) -> str:
    names = {"rate": "Outreach rate", "time": "Time per outreach",
             "used": "Suggested email used", "added": "Words added by client"}
    rows = []
    for m in p.measures:
        cur = _fmt_measure(m.key, m.current)
        prev = _fmt_measure(m.key, m.previous)
        rows.append(f"<tr><td>{names[m.key]}</td><td>{cur}</td><td>{prev}</td>"
                    f"<td>{(m.verdict or 'not enough data').title()}</td></tr>")
    head = (f"<p><b>Overall: {(p.overall or 'not enough data').title()}</b> "
            f"({p.current.start:%b %d}-{p.current.end:%d} vs "
            f"{p.previous.start:%b %d}-{p.previous.end:%d})</p>")
    return (head + "<table><tr><th>Measure</th><th>This month</th><th>Last month</th>"
            "<th>Verdict</th></tr>" + "".join(rows) + "</table>")


def _fmt_measure(key: str, v: Optional[float]) -> str:
    if v is None:
        return f.DASH
    if key == "time":
        return f"{int(v) // 60}m {int(v) % 60:02d}s"
    return f.fmt_pct(v)


_CSS = ("body{font-family:Arial,sans-serif;max-width:960px;margin:auto;color:#1f2933}"
        ".tiles{display:flex;flex-wrap:wrap;gap:8px}.tile{flex:1 0 140px;border:1px solid "
        "#dfe4ea;border-radius:6px;padding:8px}.l{font-size:12px;color:#6b7684}"
        ".v{font-size:22px;font-weight:bold}.r{font-size:11px;color:#6b7684}"
        "table{border-collapse:collapse}td,th{padding:4px 10px;border-bottom:1px solid #eee}")


def render_weekly_report(agency: str, counts: dict, window: Window,
                         progress: Optional[MtdProgress] = None) -> str:
    """Render one agency's report. Tiles and both charts come from the same `counts`."""
    tiles = f.build_tiles(counts, window.kind)
    body = [f"<h1>{escape(agency)}: {escape(window.label)}</h1>",
            '<div class="tiles">' + "".join(_tile_html(t) for t in tiles) + "</div>",
            charts.funnel_svg(counts, window.kind),
            charts.stacked_bar_svg(counts)]
    if progress is not None:
        body.append("<h2>Month to date</h2>" + _mtd_html(progress))
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{_CSS}</style>"
            f"</head><body>{''.join(body)}</body></html>")


# ── freeze, schedule, send ──────────────────────────────────────────────────────────────
class EmailSender(Protocol):
    """Anything that can deliver an HTML email."""

    def send(self, to: str, subject: str, html: str) -> str:
        """Send and return a message id."""


@dataclass
class MockSender:
    """Records emails instead of sending them."""

    outbox: List[dict] = field(default_factory=list)

    def send(self, to: str, subject: str, html: str) -> str:
        self.outbox.append({"to": to, "subject": subject, "html": html})
        return f"mock-{len(self.outbox)}"


class ReportLocked(Exception):
    """Raised when a sent report is changed."""


def html_hash(html: str) -> str:
    """Short content hash used to prove sent == reviewed."""
    return hashlib.sha256(html.encode("utf-8")).hexdigest()[:16]


class ReportStore:
    """SQLite store for frozen reports. Status: draft -> previewed -> scheduled -> sent."""

    def __init__(self, path: str = ":memory:") -> None:
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS reports (report_id TEXT PRIMARY KEY, recipient TEXT,"
            " subject TEXT, html TEXT, hash TEXT, status TEXT, send_at TEXT, sent_at TEXT,"
            " message_id TEXT)")

    def _status(self, report_id: str) -> Optional[str]:
        row = self.db.execute("SELECT status FROM reports WHERE report_id=?",
                              (report_id,)).fetchone()
        return row[0] if row else None

    def freeze_preview(self, report_id: str, recipient: str, subject: str, html: str) -> str:
        """Store the reviewed HTML. Regenerating a scheduled report cancels its schedule,
        because the operator has not reviewed the new copy's send time yet."""
        if self._status(report_id) == "sent":
            raise ReportLocked(f"{report_id} was already sent")
        h = html_hash(html)
        self.db.execute(
            "INSERT INTO reports (report_id, recipient, subject, html, hash, status) "
            "VALUES (?,?,?,?,?, 'previewed') ON CONFLICT(report_id) DO UPDATE SET "
            "recipient=excluded.recipient, subject=excluded.subject, html=excluded.html, "
            "hash=excluded.hash, status='previewed', send_at=NULL",
            (report_id, recipient, subject, html, h))
        self.db.commit()
        return h

    def schedule(self, report_id: str, send_at: datetime) -> None:
        """Queue a previewed report. Only a frozen copy can be scheduled."""
        if self._status(report_id) != "previewed":
            raise ValueError(f"{report_id} must be previewed before it is scheduled")
        self.db.execute("UPDATE reports SET status='scheduled', send_at=? WHERE report_id=?",
                        (send_at.isoformat(), report_id))
        self.db.commit()

    def send_due(self, now: datetime, sender: EmailSender) -> List[str]:
        """Send every scheduled report whose time has come, using the stored HTML."""
        rows = self.db.execute(
            "SELECT report_id, recipient, subject, html FROM reports "
            "WHERE status='scheduled' AND send_at<=? ORDER BY send_at",
            (now.isoformat(),)).fetchall()
        sent = []
        for report_id, to, subject, html in rows:
            msg_id = sender.send(to, subject, html)
            self.db.execute("UPDATE reports SET status='sent', sent_at=?, message_id=? "
                            "WHERE report_id=?", (now.isoformat(), msg_id, report_id))
            sent.append(report_id)
        self.db.commit()
        return sent

    def get(self, report_id: str) -> Optional[dict]:
        """The stored row as a dict, or None."""
        cur = self.db.execute("SELECT * FROM reports WHERE report_id=?", (report_id,))
        row = cur.fetchone()
        if row is None:
            return None
        return dict(zip([d[0] for d in cur.description], row))
