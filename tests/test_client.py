"""Client tests against canned answers for each portal page; every value is synthetic."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

import aiohttp
import pytest
from yarl import URL

from aiodigiromania import (
    DigiAccountSelectionRequired,
    DigiApiClient,
    DigiAuthError,
    DigiConnectionError,
    DigiError,
    DigiReauthRequired,
    DigiTwoFactorError,
    DigiTwoFactorRequired,
    TwoFactorContext,
    parse_date,
)
from aiodigiromania import client as client_module
from aiodigiromania.const import (
    ACCOUNT_DETAILS_URL,
    ADDRESS_CONFIRM_URL,
    ADDRESS_SELECT_URL,
    BASE_URL,
    CONNECTION_LOGS_URL,
    FIBERLINK_URL,
    INVOICES_URL,
    LOGIN_URL,
    MY_SERVICES_URL,
    TWO_FA_SEND_URL,
    TWO_FA_URL,
    TWO_FA_VALIDATE_URL,
)

FIX = Path(__file__).parent / "fixtures"
LOGIN_PAGE = f"{BASE_URL}/auth/login"
INTERNET = (
    '<a data-user="ABCDV000000001" data-action="netFiberlinkLogs">x</a>'
    "<p><strong>Adresa IPV4</strong></p></div><div><p>203.0.113.7</p></div>"
)


def page(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


class Answer:
    def __init__(self, text: str = "", status: int = 200, url: str | None = None) -> None:
        self.body, self.status, self.url = text, status, url

    async def text(self, errors: str = "strict") -> str:
        return self.body


class Portal:
    """Answers each URL from a queue; the last answer repeats. An exception is raised."""

    def __init__(self) -> None:
        self.answers: dict[str, list[Any]] = defaultdict(list)
        self.sent: list[tuple[str, str, dict[str, Any]]] = []

    def on(self, url: str, *answers: Any) -> None:
        self.answers[url] = list(answers)

    async def request(self, method: str, url: str, **kwargs: Any) -> Answer:
        self.sent.append((method, url, kwargs.get("data") or {}))
        queue = self.answers[url] or self.answers[url.split("?")[0]]
        answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(answer, Exception):
            raise answer
        answer.url = answer.url or url
        return answer


@pytest.fixture
def portal() -> Portal:
    return Portal()


@pytest.fixture
async def client(portal, monkeypatch):
    async def no_wait(_seconds: float) -> None:
        return None

    monkeypatch.setattr(client_module.asyncio, "sleep", no_wait)
    async with aiohttp.ClientSession() as session:
        digi = DigiApiClient(session)
        monkeypatch.setattr(digi._session, "request", portal.request)
        yield digi
        await digi.close()
        await digi.close()  # closing twice is harmless


# ── Session and login ───────────────────────────────────────────────────────
async def test_a_session_without_a_connector_is_refused():
    session = aiohttp.ClientSession()
    await session.close()
    with pytest.raises(DigiError, match="connector"):
        DigiApiClient(session)


async def test_cookies_survive_an_export_and_import(client):
    jar = [
        {"key": "sid", "value": "synthetic", "domain": "www.digi.ro"},
        {"key": "", "value": "no name", "domain": "www.digi.ro"},
    ]
    client.import_cookies(jar)
    exported = client.export_cookies()
    assert [(c["key"], c["value"], c["domain"]) for c in exported] == [("sid", "synthetic", "www.digi.ro")]
    client.import_cookies([])
    assert client.export_cookies() == []


@pytest.mark.parametrize("domain", ["www.digi.ro", ".digi.ro", "digi.ro"])
async def test_an_imported_cookie_is_sent_to_the_portal(client, domain):
    client.import_cookies([{"key": "sid", "value": "synthetic", "domain": domain, "secure": True}])
    sent = client._session.cookie_jar.filter_cookies(URL(INVOICES_URL))
    assert sent["sid"].value == "synthetic"


@pytest.mark.parametrize("answer", [Answer("busy", 429), Answer("down", 503), Answer("", 204), Answer(" ")])
async def test_no_answer_to_the_login_is_not_a_wrong_password(portal, client, answer):
    answer.url = LOGIN_PAGE
    portal.on(LOGIN_URL, answer)
    with pytest.raises(DigiConnectionError):
        await client.login("user@example.com", "pw")


async def test_login_returns_where_digi_sends_us(portal, client):
    portal.on(LOGIN_URL, Answer("<html>2fa</html>", url=f"{BASE_URL}/auth/2fa"))
    assert await client.login("user@example.com", "pw") == (f"{BASE_URL}/auth/2fa", "<html>2fa</html>")
    assert portal.sent[0][2]["signin-input-email"] == "user@example.com"


async def test_being_sent_back_to_the_login_page_means_a_wrong_password(portal, client):
    portal.on(LOGIN_URL, Answer("again", url=LOGIN_PAGE))
    with pytest.raises(DigiAuthError):
        await client.login("user@example.com", "pw")


@pytest.mark.parametrize("error", [aiohttp.InvalidURL(f"{BASE_URL}/secret-id"), TimeoutError()])
async def test_network_errors_are_connection_errors_without_the_url(portal, client, error):
    portal.on(LOGIN_URL, error)
    with pytest.raises(DigiConnectionError) as err:
        await client.login("user@example.com", "pw")
    assert "secret-id" not in str(err.value)


async def test_a_connection_lost_while_reading_is_a_connection_error(portal, client):
    class Broken(Answer):
        async def text(self, errors: str = "strict") -> str:
            raise aiohttp.ClientPayloadError("cut")

    portal.on(LOGIN_URL, Broken())
    with pytest.raises(DigiConnectionError):
        await client.login("user@example.com", "pw")


# ── Two-factor authentication ───────────────────────────────────────────────
def context(**sms: Any) -> TwoFactorContext:
    method = {
        "send_url": TWO_FA_SEND_URL,
        "send_payload": {"action": "send"},
        "validate_payload": {"action": "verify"},
        **sms,
    }
    return TwoFactorContext(methods={"sms": method, "email": {**method}}, html="")


async def test_the_2fa_page_is_read_and_an_unknown_one_is_refused(portal, client):
    portal.on(TWO_FA_URL, Answer(page("twofa_sms.html")), Answer("<html></html>"))
    assert "sms" in (await client.get_2fa_context()).methods
    with pytest.raises(DigiTwoFactorRequired):
        await client.get_2fa_context()


TWO_PHONES = [{"value": "a", "label": "07xx 1"}, {"value": "b", "label": "07xx 2"}]


async def test_sending_a_code_to_a_chosen_phone_then_validating_it(portal, client):
    ctx = context(target_options=TWO_PHONES)
    portal.on(TWO_FA_SEND_URL, Answer('{"error": "shown only in the length"}'))
    await client.send_2fa_code(ctx, "sms", "b")
    assert portal.sent[-1][2] == {"action": "send", "phone": "b"}

    portal.on(TWO_FA_VALIDATE_URL, Answer('{"success": true}'))
    portal.on(ADDRESS_SELECT_URL, Answer("addresses"))
    assert await client.validate_2fa_code(ctx, "sms", " 123456 ") == (ADDRESS_SELECT_URL, "addresses")
    assert portal.sent[-2][2] == {"action": "verify", "phone": "b", "code": "123456"}


async def test_a_single_phone_is_chosen_for_the_user(portal, client):
    portal.on(TWO_FA_SEND_URL, Answer())
    await client.send_2fa_code(context(target_options=TWO_PHONES[:1]), "sms")
    assert portal.sent[-1][2]["phone"] == "a"


@pytest.mark.parametrize(
    ("ctx", "method", "target"),
    [
        (context(), "push", None),
        (context(target_options=TWO_PHONES), "sms", None),
        (context(target_options=TWO_PHONES), "sms", "c"),
        (context(default_target=" "), "sms", None),
        (context(), "email", "someone"),
    ],
)
async def test_a_code_is_not_sent_without_a_clear_target(client, ctx, method, target):
    with pytest.raises(DigiTwoFactorError):
        await client.send_2fa_code(ctx, method, target)


async def test_refused_codes(portal, client):
    portal.on(TWO_FA_SEND_URL, Answer(status=500))
    with pytest.raises(DigiTwoFactorError, match="HTTP 500"):
        await client.send_2fa_code(context(), "email")
    wrong = Answer('{"success": false, "message": "Cod gresit"}')
    portal.on(TWO_FA_VALIDATE_URL, Answer("not json", 400), wrong)
    with pytest.raises(DigiTwoFactorError, match="HTTP 400"):
        await client.validate_2fa_code(context(), "email", "1")
    with pytest.raises(DigiTwoFactorError, match="Cod gresit"):
        await client.validate_2fa_code(context(), "email", "1")
    with pytest.raises(DigiTwoFactorError, match="not available"):
        await client.validate_2fa_code(context(), "push", "1")


# ── Addresses and account details ───────────────────────────────────────────
async def test_address_options_from_radios_or_the_dropdown(portal, client):
    portal.on(
        ADDRESS_SELECT_URL,
        Answer(page("address_select.html")),
        Answer(
            '<option id="address-all">Toate adresele</option>'
            '<option id="address-x">Strada Exemplu 10</option>'
        ),
    )
    assert all(o.value for o in await client.get_address_options())
    assert [(o.value, o.label) for o in await client.get_address_options()] == [("", "Strada Exemplu 10")]


async def test_confirming_an_address(portal, client):
    portal.on(
        ADDRESS_CONFIRM_URL,
        Answer('{"success": true}'),
        Answer("not json"),
        Answer('{"success": false}'),
        Answer(status=500),
    )
    await client.confirm_address("1")
    await client.confirm_address("1")
    for _ in range(2):
        with pytest.raises(DigiAccountSelectionRequired):
            await client.confirm_address("1")


async def test_the_address_map_and_client_code_are_best_effort(portal, client):
    select = '<select id="my-services-address-select"><option value="42">Strada Exemplu 10</option></select>'
    portal.on(MY_SERVICES_URL, Answer(select), Answer(status=500), TimeoutError())
    assert await client.async_fetch_address_map() == {"42": "Strada Exemplu 10"}
    assert await client.async_fetch_address_map() == {}
    assert await client.async_fetch_address_map() == {}

    found = Answer("Cod client: </b>12345")
    portal.on(ACCOUNT_DETAILS_URL, found, Answer("-"), Answer(status=500), TimeoutError())
    assert await client.async_fetch_client_code() == "12345"
    for _ in range(3):
        assert await client.async_fetch_client_code() is None


# ── Internet service ────────────────────────────────────────────────────────
async def test_no_internet_service_is_told_apart_from_no_answer(portal, client):
    portal.on(FIBERLINK_URL, Answer(INTERNET), Answer("<p>TV</p>"), Answer("gone", 404))
    info = await client.async_fetch_internet("1")
    assert info and info["ipv4"] == "203.0.113.7" and info["username"] == "ABCDV000000001"
    assert await client.async_fetch_internet("1") is None
    assert await client.async_fetch_internet("1") is None

    portal.on(FIBERLINK_URL, Answer("busy", 503), Answer("", 204), Answer("slow", 429), TimeoutError())
    for _ in range(4):
        with pytest.raises(DigiConnectionError):
            await client.async_fetch_internet("1")
    portal.on(FIBERLINK_URL, Answer("login", url=LOGIN_PAGE))
    with pytest.raises(DigiReauthRequired):
        await client.async_fetch_internet("1")


async def test_connection_logs(portal, client):
    args = ("1", "ABCDV000000001", "2026-11-01", "2026-11-30")
    logs = Answer(page("connection_logs.html"))
    portal.on(CONNECTION_LOGS_URL, logs, Answer("popup-content-error"), Answer("busy", 429))
    assert await client.async_fetch_connection_logs(*args)
    assert await client.async_fetch_connection_logs(*args) == []
    with pytest.raises(DigiConnectionError):
        await client.async_fetch_connection_logs(*args)


# ── Invoices ────────────────────────────────────────────────────────────────
DETAILS = f"{BASE_URL}/my-account/invoices/details"


async def test_invoices_are_grouped_by_address_and_paid_details_are_cached(portal, client):
    portal.on(INVOICES_URL, Answer("", 204), Answer(page("invoices_page.html")))
    portal.on(DETAILS, Answer(page("invoice_detail_modern.html")))
    cache: dict[str, Any] = {"no longer listed": None}
    data = await client.async_fetch_data(history_limit=6, detail_cache=cache)

    assert data.invoices_by_address
    for address in data.invoices_by_address.values():
        assert address.latest is address.history[0]
        dates = [parse_date(i["issue_date"]) for i in address.history]
        assert dates == sorted(dates, reverse=True)
    assert "no longer listed" not in cache

    fetched = len([s for s in portal.sent if s[1].startswith(DETAILS)])
    await client.async_fetch_data(history_limit=6, detail_cache=cache)
    again = len([s for s in portal.sent if s[1].startswith(DETAILS)]) - fetched
    assert again <= fetched
    assert (await client.async_fetch_data(history_limit=1)).invoices_by_address


async def test_invoice_failures(portal, client):
    portal.on(INVOICES_URL, Answer("login", url=LOGIN_PAGE))
    with pytest.raises(DigiReauthRequired):
        await client.async_fetch_data()
    portal.on(INVOICES_URL, Answer("", 204))
    with pytest.raises(DigiError, match="empty page"):
        await client.async_fetch_data()
    portal.on(INVOICES_URL, Answer("<html>nothing</html>"))
    with pytest.raises(DigiError, match="No invoices"):
        await client.async_fetch_data()

    portal.on(INVOICES_URL, Answer(page("invoices_page.html")))
    portal.on(DETAILS, Answer(status=500))
    with pytest.raises(DigiError) as err:
        await client.async_fetch_data()
    assert str(err.value) == "Failed to fetch invoice details: HTTP 500"


async def test_a_malformed_invoice_list_is_a_digi_error(portal, client):
    portal.on(INVOICES_URL, Answer('<script id="client-invoices-cfg">{oops</script>'))
    with pytest.raises(DigiError, match="Invalid invoice config"):
        await client.async_fetch_data()
