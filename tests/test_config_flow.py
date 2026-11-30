"""Tests for the config flow."""

from __future__ import annotations

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.mist_automation.const import (
    CONF_API_KEY,
    CONF_CUSTOMER_ID,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    DOMAIN,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .conftest import CUSTOMER, DASHBOARD, DASHBOARD_URL, KEY, URL

USER_INPUT = {CONF_URL: "hub.example.com/", CONF_CUSTOMER_ID: CUSTOMER.upper(), CONF_API_KEY: KEY}


async def test_user_flow(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(DASHBOARD_URL, json=DASHBOARD)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Acme"
    assert result["data"] == {CONF_URL: URL, CONF_CUSTOMER_ID: CUSTOMER, CONF_API_KEY: KEY}
    assert result["result"].unique_id == CUSTOMER


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({CONF_URL: "http://hub.example.com"}, {CONF_URL: "invalid_url"}),
        ({CONF_CUSTOMER_ID: "nope"}, {CONF_CUSTOMER_ID: "invalid_customer_id"}),
        ({CONF_API_KEY: "secret"}, {CONF_API_KEY: "invalid_api_key"}),
    ],
)
async def test_input_checked_before_calling_hub(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    change: dict[str, Any],
    error: dict[str, str],
) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, **change}
    )
    assert result["errors"] == error
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    ("status", "body", "error"),
    [
        (401, None, "invalid_auth"),
        (429, None, "rate_limited"),
        (503, None, "cannot_connect"),
        (200, {**DASHBOARD, "api_version": 2}, "unsupported_version"),
    ],
)
async def test_hub_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    status: int,
    body: dict | None,
    error: str,
) -> None:
    aioclient_mock.get(DASHBOARD_URL, status=status, json=body)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    # The key is never offered back as a suggested value.
    for marker in result["data_schema"].schema:
        if marker == CONF_API_KEY:
            assert not (marker.description or {}).get("suggested_value")


async def test_already_configured(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    aioclient_mock.get(DASHBOARD_URL, json=DASHBOARD)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    new_key = "rah_" + "B" * 43
    aioclient_mock.get(DASHBOARD_URL, json=DASHBOARD)
    result = await config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: new_key}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data[CONF_API_KEY] == new_key


async def test_options(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    aioclient_mock.get(DASHBOARD_URL, json=DASHBOARD)
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_INTERVAL: 600}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options == {CONF_SCAN_INTERVAL: 600}
