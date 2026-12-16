"""Endpoints and browser identity for the Digi customer portal."""

from __future__ import annotations

from typing import Final

# ── Digi web endpoints ──────────────────────────────────────────────────────
BASE_URL: Final = "https://www.digi.ro"
LOGIN_URL: Final = f"{BASE_URL}/auth/login?redirectTo=%2F"
TWO_FA_URL: Final = f"{BASE_URL}/auth/2fa?redirectTo=%2F"
TWO_FA_SEND_URL: Final = f"{BASE_URL}/api-post-2fa-send-code"
TWO_FA_VALIDATE_URL: Final = f"{BASE_URL}/api-post-2fa-validate-code"
ADDRESS_SELECT_URL: Final = f"{BASE_URL}/auth/address-select?redirectTo=%2F"
ADDRESS_CONFIRM_URL: Final = f"{BASE_URL}/store/address-confirm-existing"
INVOICES_URL: Final = f"{BASE_URL}/my-account/invoices"
ACCOUNT_DETAILS_URL: Final = f"{BASE_URL}/my-account/account-details"
MY_SERVICES_URL: Final = f"{BASE_URL}/my-account/my-services"
FIBERLINK_URL: Final = f"{BASE_URL}/my-account/my-services/fiberlink"
# Connection (PPPoE session) logs for a FiberLink line; returns a sessions table.
CONNECTION_LOGS_URL: Final = f"{BASE_URL}/my-account/my-services/fiberlink-logs-xhr"

# Seconds per request; the invoices page can be slow to build.
REQUEST_TIMEOUT: Final = 60

USER_AGENT: Final = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/146.0.0.0 Safari/537.36"
)
