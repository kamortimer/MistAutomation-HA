"""Tests for the hub client."""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.mist_automation.api import (
    HubAuthError,
    HubClient,
    HubError,
    HubRateLimitError,
    HubUnavailableError,
    is_api_key,
    normalize_customer_id,
    normalize_url,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .conftest import CUSTOMER, DASHBOARD, DASHBOARD_URL, KEY, URL


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("hub.example.com", "https://hub.example.com"),
        ("https://hub.example.com/", "https://hub.example.com"),
        ("https://hub.example.com:8443", "https://hub.example.com:8443"),
    ],
)
def test_normalize_url(raw: str, expected: str) -> None:
    assert normalize_url(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["http://hub.example.com", "https://u:p@hub.example.com", "https://hub.example.com/x", ""],
)
def test_normalize_url_rejects(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize_url(raw)


def test_ids_and_keys() -> None:
    assert normalize_customer_id(f" {CUSTOMER.upper()} ") == CUSTOMER
    with pytest.raises(ValueError):
        normalize_customer_id("not-a-uuid")
    assert is_api_key(KEY)
    assert not is_api_key("rah_short")
    assert not is_api_key("A" * 47)


def _client(hass: HomeAssistant, mock: AiohttpClientMocker) -> HubClient:
    return HubClient(async_get_clientsession(hass), URL, CUSTOMER, KEY)


async def test_dashboard_sends_key_in_header_only(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(DASHBOARD_URL, json=DASHBOARD)
    assert (await _client(hass, aioclient_mock).get_dashboard())["customer"]["name"] == "Acme"
    _method, url, _data, headers = aioclient_mock.mock_calls[0]
    assert headers["Authorization"] == f"Bearer {KEY}"
    assert KEY not in str(url)


@pytest.mark.parametrize(
    ("status", "headers", "error", "retry_after"),
    [
        (401, {}, HubAuthError, None),
        (429, {"Retry-After": "60"}, HubRateLimitError, 60),
        (503, {"Retry-After": "30"}, HubUnavailableError, 30),
        (404, {}, HubError, None),
    ],
)
async def test_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    status: int,
    headers: dict[str, str],
    error: type[HubError],
    retry_after: float | None,
) -> None:
    aioclient_mock.get(DASHBOARD_URL, status=status, headers=headers, text="x")
    with pytest.raises(error) as info:
        await _client(hass, aioclient_mock).get_dashboard()
    assert info.value.retry_after == retry_after


async def test_rejects_non_dashboard_body(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(DASHBOARD_URL, json=["nope"])
    with pytest.raises(HubUnavailableError):
        await _client(hass, aioclient_mock).get_dashboard()
