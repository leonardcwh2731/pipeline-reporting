"""Load the synthetic JSON fixtures into model objects."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

from .models import Contact, Estimate, OutreachSession

_DATE_FIELDS = ("suggested_on", "initial_sent", "fu1_sent", "fu2_sent", "first_reply_on",
                "meeting_on", "referral_on", "proposal_on", "closed_on")


def _d(v: Optional[str]) -> Optional[date]:
    return date.fromisoformat(v) if v else None


def contact_from_dict(d: dict) -> Contact:
    """Build a Contact from a fixture row."""
    kwargs = {k: _d(d.get(k)) for k in _DATE_FIELDS}
    return Contact(
        contact_id=d["contact_id"], name=d["name"], company=d["company"],
        bounced=bool(d.get("bounced")), after_action=bool(d.get("after_action")),
        estimates=[Estimate(_d(e["on"]), float(e["value"])) for e in d.get("estimates", [])],
        **kwargs)


def load_agencies(path: Path) -> Dict[str, dict]:
    """{agency_id: {"name": str, "contacts": [Contact], "sessions": [OutreachSession]}}."""
    raw = json.loads(Path(path).read_text())
    out = {}
    for agency in raw["agencies"]:
        out[agency["agency_id"]] = {
            "name": agency["name"],
            "contacts": [contact_from_dict(c) for c in agency["contacts"]],
            "sessions": [OutreachSession(_d(s["sent_on"]), s.get("seconds"),
                                         s.get("kept_pct"), s.get("added_pct"))
                         for s in agency["sessions"]],
        }
    return out


def all_contacts(agencies: Dict[str, dict]) -> List[Contact]:
    """Every contact across agencies (useful for a portfolio view)."""
    return [c for a in agencies.values() for c in a["contacts"]]
