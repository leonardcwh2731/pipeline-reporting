from __future__ import annotations

from datetime import date

import pytest

from pipeline_reporting.models import Contact, Estimate


def make(cid: str = "c1", suggested: date = date(2026, 11, 2), **kw) -> Contact:
    """A contact with sensible defaults; override any field by keyword."""
    return Contact(contact_id=cid, name="Test Person", company="Acme Studio",
                   suggested_on=suggested, **kw)


@pytest.fixture
def mk():
    return make


@pytest.fixture
def est():
    return Estimate
