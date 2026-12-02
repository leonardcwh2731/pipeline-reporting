"""Plain data shapes shared by the funnel, the charts and the reports."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional, Tuple


@dataclass(frozen=True)
class Estimate:
    """One price the agency quoted to a contact. A later estimate replaces an earlier one."""

    on: date
    value: float


@dataclass
class Contact:
    """One suggested contact and every dated event we know about them.

    Every outcome carries its own date. That is what lets a reply count in the week it
    happened rather than the week the contact was suggested.
    """

    contact_id: str
    name: str
    company: str
    suggested_on: date
    initial_sent: Optional[date] = None
    fu1_sent: Optional[date] = None
    fu2_sent: Optional[date] = None
    bounced: bool = False
    first_reply_on: Optional[date] = None
    meeting_on: Optional[date] = None
    referral_on: Optional[date] = None
    proposal_on: Optional[date] = None
    closed_on: Optional[date] = None
    estimates: List[Estimate] = field(default_factory=list)
    after_action: bool = False  # the client asked us to stop (bad contact, reach out later)

    def sends(self) -> List[Tuple[str, date]]:
        """The (stage, send date) pairs that actually happened, in stage order."""
        out = []
        for stage, sent in (("initial", self.initial_sent), ("fu1", self.fu1_sent),
                            ("fu2", self.fu2_sent)):
            if sent is not None:
                out.append((stage, sent))
        return out

    def latest_estimate(self) -> Optional[float]:
        """The newest quoted value, or None. A revised proposal supersedes; it does not add."""
        if not self.estimates:
            return None
        return max(self.estimates, key=lambda e: e.on).value


@dataclass(frozen=True)
class OutreachSession:
    """How one outreach email was written: time spent and how much of our draft survived."""

    sent_on: date
    seconds: Optional[float]   # None when the gap could not be measured
    kept_pct: Optional[float]  # share of the suggested draft the client kept
    added_pct: Optional[float]  # share of the sent email the client wrote themselves
