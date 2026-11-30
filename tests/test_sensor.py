"""Tests for setup and the sensors."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant

from .conftest import DASHBOARD, DASHBOARD_URL


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_sensors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    aioclient_mock.get(DASHBOARD_URL, json=DASHBOARD)
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED

    expected = {
        "energy_used": ("70", "kWh"),
        "energy_cost": ("17.5", "GBP"),
        "energy_saved": ("10", "kWh"),
        "money_saved": ("2.5", "GBP"),
        "co2_saved": ("2.07", "kg"),
        "potential_energy": ("5.5", "kWh"),
        "potential_cost": ("1.38", "GBP"),
        "potential_co2": ("1.14", "kg"),
        "projected_energy": ("600", "kWh"),
        "projected_cost": ("150", "GBP"),
        "projected_co2": ("124.2", "kg"),
        "co2_equivalent": ("0.0941", "trees"),
        "wifi_clients": ("20", None),
        "busiest_floor": ("First", None),
        "busiest_network": ("Corp", None),
        "peak_clients_today": ("12", None),
        "price_per_kwh": ("0.25", "GBP/kWh"),
        "figures_updated": ("2026-11-30T12:00:00+00:00", None),
    }
    for key, (value, unit) in expected.items():
        state = hass.states.get(f"sensor.mist_automation_{key}")
        assert state is not None, key
        assert state.state == value, key
        assert state.attributes.get("unit_of_measurement") == unit, key

    wifi = hass.states.get("sensor.mist_automation_wifi_clients")
    assert wifi.attributes["floors"] == DASHBOARD["wifi"]["floors"]
    assert hass.states.get("sensor.mist_automation_busiest_floor").attributes["clients"] == 12


async def test_missing_figures_are_unknown(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    body = {
        **DASHBOARD,
        "projected": {
            "month_kwh": None,
            "month_cost": None,
            "month_co2_kg": None,
            "based_on_hours": None,
        },
        "wifi": {
            "total_clients": 0,
            "counted_at": None,
            "busiest_floor": None,
            "busiest_network": None,
            "floors": [],
        },
        "client_trend": [],
    }
    aioclient_mock.get(DASHBOARD_URL, json=body)
    await _setup(hass, config_entry)
    for key in ("projected_energy", "busiest_floor", "busiest_network", "peak_clients_today"):
        assert hass.states.get(f"sensor.mist_automation_{key}").state == "unknown", key


async def test_unavailable_then_reauth(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    aioclient_mock.get(DASHBOARD_URL, json=DASHBOARD)
    await _setup(hass, config_entry)

    aioclient_mock.clear_requests()
    aioclient_mock.get(DASHBOARD_URL, status=503, headers={"Retry-After": "30"}, text="x")
    freezer.tick(timedelta(seconds=301))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.mist_automation_wifi_clients").state == STATE_UNAVAILABLE

    aioclient_mock.clear_requests()
    aioclient_mock.get(DASHBOARD_URL, status=401, text="Unauthorized")
    freezer.tick(timedelta(seconds=301))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress()
    assert any(f["context"]["source"] == SOURCE_REAUTH for f in flows)


async def test_setup_retries_when_hub_down(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    aioclient_mock.get(DASHBOARD_URL, status=503, text="x")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    aioclient_mock.get(DASHBOARD_URL, json=DASHBOARD)
    await _setup(hass, config_entry)
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_diagnostics_redact_key(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    from custom_components.mist_automation.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    aioclient_mock.get(DASHBOARD_URL, json=DASHBOARD)
    await _setup(hass, config_entry)
    diag = await async_get_config_entry_diagnostics(hass, config_entry)
    assert diag["entry"]["api_key"] == "**REDACTED**"
    assert diag["dashboard"]["customer"]["name"] == "Acme"
