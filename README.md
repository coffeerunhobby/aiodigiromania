# aiodigiromania

Async Python client for Digi (RCS & RDS) România customer accounts. It powers the
[Digi (RCS & RDS)](https://github.com/coffeerunhobby/ha-digi-rds-rcs) Home Assistant
integration.

Unofficial; not affiliated with or endorsed by Digi.

## Usage

Digi has no public API, so the client drives the customer portal the way a browser
does. Signing in may need a code sent by SMS or e-mail; after that, the session
cookies are enough.

```python
import aiohttp
from aiodigiromania import DigiApiClient

async with aiohttp.ClientSession() as session:
    client = DigiApiClient(session)
    url, html = await client.login("user@example.com", "password")
    if "/auth/2fa" in url:
        context = await client.get_2fa_context(html)
        await client.send_2fa_code(context, "sms")
        await client.validate_2fa_code(context, "sms", input("Code: "))

    data = await client.async_fetch_data()
    for address in data.invoices_by_address.values():
        print(address.address, address.latest["amount"], address.amount_due)
    print("to pay in all:", data.total_due)

    cookies = client.export_cookies()  # keep these safe: they are a working login
    await client.close()
```

Next time, `client.import_cookies(cookies)` replaces the sign-in. An account with
several addresses may also be sent to an address page: see `get_address_options` and
`confirm_address`.

`async_fetch_internet(address_id)` returns the internet service at an address, or
`None` when there is none; `async_fetch_connection_logs` lists its finished
connection sessions with the traffic of each.

Errors are subclasses of `DigiError`: `DigiAuthError` (wrong password),
`DigiReauthRequired` (the saved session expired), `DigiTwoFactorRequired`,
`DigiTwoFactorError`, `DigiAccountSelectionRequired` and `DigiConnectionError`
(unreachable, or no usable answer). Messages never quote URLs or invoice numbers.

## License

MIT
