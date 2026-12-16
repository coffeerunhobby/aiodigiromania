"""Data models for Digi (RCS & RDS) customer accounts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class InvoiceSummary:
    """A single invoice row scraped from the invoices listing page."""

    invoice_id: str
    address_key: str
    address: str
    issue_date: str
    due_date: str
    description: str
    amount: float | None
    # True for the "Facturi curente" section (current/unpaid), False for the
    # "Facturi achitate" archive — decides which invoice details to fetch.
    is_current: bool = False


@dataclass(slots=True)
class InvoiceDetail:
    """Detailed invoice data fetched from the invoice details endpoint."""

    invoice_id: str
    invoice_number: str | None
    issue_date: str | None
    due_date: str | None
    total: float | None
    rest: float | None
    status: str | None
    pdf_url: str | None
    services: list[dict[str, Any]] = field(default_factory=list)


@dataclass(slots=True)
class AddressInvoices:
    """All invoices grouped under a single Digi address."""

    address_key: str
    address: str
    latest: dict[str, Any]
    history: list[dict[str, Any]]
    unpaid_count: int

    @property
    def unpaid(self) -> list[dict[str, Any]]:
        """The invoices with something left to pay."""
        return [
            item
            for item in [i for i in self.history if i] or [self.latest]
            if float(item.get("rest") or 0.0) > 0
            or "neach" in str(item.get("status") or "").lower()
        ]

    @property
    def amount_due(self) -> float:
        """What is left to pay at this address, partial payments included."""
        due = (float(item.get("rest") or item.get("amount") or 0.0) for item in self.unpaid)
        return round(sum(max(amount, 0.0) for amount in due), 2)


@dataclass(slots=True)
class ConnectionSession:
    """A single FiberLink connection (PPPoE) session from the logs page.

    Timestamps are naive ISO strings in Digi's local time (Europe/Bucharest);
    ``connect`` is the stable de-duplication key. ``disconnect`` may be None for
    a session that is still open (not yet seen in practice — the log only lists
    completed sessions — but tolerated by the model).
    """

    connect: str | None
    disconnect: str | None
    duration: str | None
    ip: str | None
    mac: str | None
    download_bytes: int | None
    upload_bytes: int | None


@dataclass(slots=True)
class DigiData:
    """Raw payload returned by the API client after a fetch."""

    account_label: str | None
    account_id: str | None
    invoices_by_address: dict[str, AddressInvoices]
    last_update: datetime
    needs_reauth: bool = False

    @property
    def total_due(self) -> float:
        """What is left to pay across all the addresses of the account."""
        return round(sum(a.amount_due for a in self.invoices_by_address.values()), 2)


# ── Auth-flow value objects ─────────────────────────────
@dataclass(slots=True)
class TwoFactorOption:
    value: str
    label: str


@dataclass(slots=True)
class TwoFactorContext:
    methods: dict[str, dict[str, Any]]
    html: str
    selections: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class AddressOption:
    value: str
    label: str
