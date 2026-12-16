"""Dates as Digi writes them."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from aiodigiromania import parse_date
from aiodigiromania.dates import sort_key


@pytest.mark.parametrize("text", ["30-06-2026", " 30.06.2026 ", "30/06/2026"])
def test_every_separator(text):
    assert parse_date(text) == date(2026, 6, 30)


@pytest.mark.parametrize("text", [None, "", "30-06", "31-02-2026", "a-b-c"])
def test_anything_else_is_none_and_sorts_first(text):
    assert parse_date(text) is None
    assert sort_key(text) == datetime.min
