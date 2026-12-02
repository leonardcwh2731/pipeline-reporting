from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location("msd", ROOT / "scripts" / "make_sample_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_fixtures_are_deterministic_and_synthetic():
    mod = _load()
    a, b = mod.build(), mod.build()
    assert a == b
    assert all("(fictional)" in ag["name"] for ag in a["agencies"])


def test_fixture_events_never_run_ahead_of_today():
    mod = _load()
    today = mod.TODAY.isoformat()
    for ag in mod.build()["agencies"]:
        for c in ag["contacts"]:
            for k, v in c.items():
                if k.endswith(("_on", "_sent")) and v:
                    assert v <= today, (k, v)
