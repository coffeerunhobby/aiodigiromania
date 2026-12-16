"""What is left to pay, per address and in total; every value is synthetic."""

from __future__ import annotations

from datetime import datetime

from aiodigiromania import AddressInvoices, DigiData


def address(*items):
    return AddressInvoices("k", "Strada Exemplu 10", items[0], list(items), 0)


PAID = {"amount": 50.0, "rest": 0.0, "status": "Achitată"}
PARTLY = {"amount": 80.0, "rest": 30.5, "status": "Neachitată"}
NO_REST = {"amount": 20.1, "rest": None, "status": "Neachitată"}
CREDIT = {"amount": -5.0, "rest": None, "status": "Neachitată"}


def test_the_total_adds_what_is_left_at_every_address():
    first, second, third = address(PAID, PARTLY, NO_REST), address(PAID), address(CREDIT)
    assert first.unpaid == [PARTLY, NO_REST] and first.amount_due == 50.6
    assert second.unpaid == [] and second.amount_due == 0
    assert third.amount_due == 0
    data = DigiData(None, None, {"a": first, "b": second, "c": third}, datetime(2026, 12, 1))
    assert data.total_due == 50.6


def test_an_address_without_history_uses_its_latest_invoice():
    assert AddressInvoices("k", "x", PARTLY, [], 1).amount_due == 30.5
