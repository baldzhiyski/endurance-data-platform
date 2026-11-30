"""The HTTP client every call to Strava goes through.

Its TLS settings come from the operating system's certificate store (the
`truststore` package) instead of Python's defaults, for two reasons seen on
the owner's Windows machine:
  - a company proxy that inspects HTTPS signs traffic with its own certificate,
    which Windows trusts but Python's bundled list does not;
  - with SSLKEYLOGFILE set, Python's ssl.create_default_context() crashes
    there ("no OPENSSL_Applink"). truststore builds its context without it.
"""

import ssl

import httpx
import truststore

TIMEOUT_SECONDS = 10


def ssl_context() -> ssl.SSLContext:
    return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)


def new_http_client() -> httpx.AsyncClient:
    """A client for Strava. Use it with `async with` so its connections close."""
    return httpx.AsyncClient(timeout=TIMEOUT_SECONDS, verify=ssl_context())
