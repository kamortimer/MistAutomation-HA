"""Async client for the ROC Automation Hub's customer dashboard API (v1).

The integration never talks to Juniper Mist directly. It reads one customer's dashboard figures
from the hub: GET /api/public/v1/customers/{customerId}/dashboard with a ``rah_`` bearer key.
See the hub's docs/dashboard-api.md (Mist-Only branch).
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit
import uuid

import aiohttp

TIMEOUT = aiohttp.ClientTimeout(total=30)
API_KEY_RE = re.compile(r"^rah_[A-Za-z0-9_-]{43}$")


class HubError(Exception):
    """The hub could not give us the figures."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        """Keep the hub's Retry-After (seconds), when it sent one."""
        super().__init__(message)
        self.retry_after = retry_after


class HubAuthError(HubError):
    """401: wrong key or customer ID, revoked key or unknown customer (the hub won't say which)."""


class HubRateLimitError(HubError):
    """429: too many requests for this key, or too many failed attempts from this address."""


class HubUnavailableError(HubError):
    """503, another server error, or the hub could not be reached."""


def normalize_url(url: str) -> str:
    """Validate and tidy the hub address: https only, no path, query or credentials."""
    url = url.strip().rstrip("/")
    if "://" not in url:
        url = f"https://{url}"
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username
        or parts.password
        or parts.query
        or parts.fragment
        or parts.path not in ("", "/")
    ):
        raise ValueError("invalid_url")
    return f"https://{parts.netloc}"


def normalize_customer_id(customer_id: str) -> str:
    """The customer's UUID in lower case; ValueError if it is not a UUID."""
    return str(uuid.UUID(customer_id.strip())).lower()


def is_api_key(key: str) -> bool:
    """Whether the text has the hub's key format (rah_ + 43 base64url characters)."""
    return bool(API_KEY_RE.match(key.strip()))


def _retry_after(res: aiohttp.ClientResponse) -> float | None:
    try:
        return max(0.0, float(res.headers.get("Retry-After", "")))
    except ValueError:
        return None


class HubClient:
    """Reads one customer's dashboard figures."""

    def __init__(
        self, session: aiohttp.ClientSession, url: str, customer_id: str, api_key: str
    ) -> None:
        """Create a client; the key is only ever sent in the Authorization header."""
        self._session = session
        self._url = normalize_url(url)
        self._customer_id = normalize_customer_id(customer_id)
        self._api_key = api_key.strip()

    @property
    def url(self) -> str:
        """The hub address."""
        return self._url

    async def get_dashboard(self) -> dict[str, Any]:
        """GET the customer's dashboard figures."""
        endpoint = f"{self._url}/api/public/v1/customers/{self._customer_id}/dashboard"
        headers = {"Authorization": f"Bearer {self._api_key}", "Accept": "application/json"}
        try:
            async with self._session.get(
                endpoint, headers=headers, timeout=TIMEOUT, allow_redirects=False
            ) as res:
                if res.status == 401:
                    raise HubAuthError("The hub did not accept the customer ID and API key")
                if res.status == 429:
                    raise HubRateLimitError(
                        "The hub is rate-limiting requests", _retry_after(res) or 60
                    )
                if res.status == 404:
                    raise HubError("This hub does not offer the dashboard API")
                if res.status != 200:
                    raise HubUnavailableError(
                        f"The hub could not load the figures ({res.status})", _retry_after(res)
                    )
                body = await res.json(content_type=None)
        except (TimeoutError, aiohttp.ClientError, ValueError) as err:
            raise HubUnavailableError(f"Could not read the hub: {err}") from err
        if not isinstance(body, dict) or not isinstance(body.get("customer"), dict):
            raise HubUnavailableError("The hub's answer was not dashboard figures")
        return body
