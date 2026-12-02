"""Generate synthetic fixtures for the demo and tests. Nothing here is real data.

Three fake agencies, each with suggested contacts and dated events (sends, replies,
meetings, proposals). Faker with a fixed seed, so the output is identical on every run.
"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

SEED = 20261120
TODAY = date(2026, 11, 20)
START = date(2026, 8, 3)
OUT = Path(__file__).resolve().parent.parent / "data" / "sample" / "agencies.json"

# example values: per-agency behaviour so the three reports look different
AGENCIES = [
    {"agency_id": "agency-a", "name": "Northwind Video Co. (fictional)", "reach": 0.82,
     "reply": 0.11, "meet": 0.6, "per_day": 2},
    {"agency_id": "agency-b", "name": "Acme Creative Studio (fictional)", "reach": 0.7,
     "reply": 0.09, "meet": 0.4, "per_day": 2},
    {"agency_id": "agency-c", "name": "Harbor Lane Marketing (fictional)", "reach": 0.6,
     "reply": 0.15, "meet": 0.2, "per_day": 1},
]


def _weekdays(start: date, end: date):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


def _iso(d):
    return d.isoformat() if d and d <= TODAY else None


def _contact(fake: Faker, rng: random.Random, cfg: dict, n: int, suggested: date) -> dict:
    c = {"contact_id": f"{cfg['agency_id']}-{n:04d}", "name": fake.name(),
         "company": fake.company(), "suggested_on": suggested.isoformat(), "estimates": []}
    if rng.random() > cfg["reach"]:
        c["after_action"] = rng.random() < 0.2
        return c
    initial = suggested + timedelta(days=rng.randint(0, 6))
    c["initial_sent"] = _iso(initial)
    if not c["initial_sent"]:
        return c
    c["bounced"] = rng.random() < 0.04
    if c["bounced"]:
        return c
    reply = None
    if rng.random() < cfg["reply"]:
        reply = initial + timedelta(days=rng.randint(1, 6))
    else:
        fu1 = initial + timedelta(days=14)
        if rng.random() < 0.65 and _iso(fu1):
            c["fu1_sent"] = fu1.isoformat()
            if rng.random() < cfg["reply"] * 0.6:
                reply = fu1 + timedelta(days=rng.randint(1, 5))
            else:
                fu2 = fu1 + timedelta(days=14)
                if rng.random() < 0.55 and _iso(fu2):
                    c["fu2_sent"] = fu2.isoformat()
                    if rng.random() < cfg["reply"] * 0.4:
                        reply = fu2 + timedelta(days=rng.randint(1, 5))
    c["first_reply_on"] = _iso(reply)
    if not c["first_reply_on"] or rng.random() > cfg["meet"]:
        return c
    meeting = reply + timedelta(days=rng.randint(3, 15))
    c["meeting_on"] = _iso(meeting)
    if not c["meeting_on"]:
        return c
    if rng.random() < 0.25:
        c["referral_on"] = _iso(meeting + timedelta(days=rng.randint(2, 20)))
    if rng.random() < 0.6:
        proposal = meeting + timedelta(days=rng.randint(3, 14))
        c["proposal_on"] = _iso(proposal)
        if c["proposal_on"]:
            value = rng.choice([8_500, 12_000, 18_000, 25_000, 40_000])
            c["estimates"].append({"on": proposal.isoformat(), "value": value})
            if rng.random() < 0.35:  # a revised proposal replaces the first figure
                revised = proposal + timedelta(days=rng.randint(4, 12))
                if _iso(revised):
                    c["estimates"].append({"on": revised.isoformat(),
                                           "value": round(value * 0.85)})
            if rng.random() < 0.45:
                c["closed_on"] = _iso(proposal + timedelta(days=rng.randint(7, 30)))
    return c


def _sessions(rng: random.Random, contacts: list) -> list:
    out = []
    for c in contacts:
        if not c.get("initial_sent"):
            continue
        sent = date.fromisoformat(c["initial_sent"])
        trend = 0.85 if sent.month == 11 else 1.0  # writing gets faster in November
        secs = None if rng.random() < 0.1 else round(rng.lognormvariate(5.3, 0.4) * trend)
        kept = round(min(100.0, rng.gauss(78 if sent.month == 11 else 74, 9)), 1)
        out.append({"sent_on": c["initial_sent"], "seconds": secs, "kept_pct": kept,
                    "added_pct": round(max(0.0, rng.gauss(18, 6)), 1)})
    return out


def build() -> dict:
    """Build the full fixture document."""
    fake = Faker("en_US")
    fake.seed_instance(SEED)
    rng = random.Random(SEED)
    agencies = []
    for cfg in AGENCIES:
        contacts, n = [], 0
        for day in _weekdays(START, TODAY):
            for _ in range(cfg["per_day"]):
                n += 1
                contacts.append(_contact(fake, rng, cfg, n, day))
        agencies.append({"agency_id": cfg["agency_id"],
                         "name": cfg["name"],
                         "contacts": contacts, "sessions": _sessions(rng, contacts)})
    return {"generated_for": TODAY.isoformat(), "agencies": agencies}


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = build()
    OUT.write_text(json.dumps(doc, indent=1, sort_keys=True))
    total = sum(len(a["contacts"]) for a in doc["agencies"])
    print(f"wrote {OUT.relative_to(OUT.parents[2])}: {len(doc['agencies'])} agencies, "
          f"{total} contacts")


if __name__ == "__main__":
    main()
