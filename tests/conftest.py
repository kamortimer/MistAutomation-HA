"""Fixtures for Mist Automation tests."""

from __future__ import annotations

import copy
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.mist_automation.const import (
    CONF_API_KEY,
    CONF_CUSTOMER_ID,
    CONF_URL,
    DOMAIN,
)

URL = "https://hub.example.com"
CUSTOMER = "3f1c6a2e-8b4d-4c1e-9f2a-1b2c3d4e5f60"
KEY = "rah_" + "A" * 43
DASHBOARD_URL = f"{URL}/api/public/v1/customers/{CUSTOMER}/dashboard"

# The example body from the hub's docs/dashboard-api.md.
DASHBOARD: dict[str, Any] = {
    "api_version": 1,
    "generated_at": "2026-11-30T12:00:00.000Z",
    "period": {"from": "2026-11-23T12:00:00.000Z", "to": "2026-11-30T12:00:00.000Z", "days": 7},
    "customer": {"id": CUSTOMER, "name": "Acme"},
    "currency": "GBP",
    "price_per_kwh": 0.25,
    "power": {
        "used_kwh": 70,
        "used_cost": 17.5,
        "saved_kwh": 10,
        "saved_cost": 2.5,
        "saved_co2_kg": 2.07,
        "has_baseline": True,
    },
    "potential_savings": {"kwh": 5.5, "cost": 1.38, "co2_kg": 1.14, "estimate": True},
    "wifi": {
        "total_clients": 20,
        "counted_at": "2026-11-30T11:46:00Z",
        "busiest_floor": {"name": "First", "clients": 12},
        "busiest_network": {"ssid": "Corp", "clients": 17},
        "floors": [{"name": "Ground", "clients": 8}, {"name": "First", "clients": 12}],
    },
    "client_trend": [
        {"day": "2026-11-29", "peak_clients": 31},
        {"day": "2026-11-30", "peak_clients": 12},
    ],
    "projected": {"month_kwh": 600, "month_cost": 150, "month_co2_kg": 124.2, "based_on_hours": 84},
    "co2_equivalent": {
        "type": "trees",
        "label": "Trees planted",
        "value": 0.0941,
        "saved_co2_kg": 2.07,
    },
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load the custom integration in every test."""
    return


@pytest.fixture
def dashboard() -> dict[str, Any]:
    """A fresh copy of the dashboard body."""
    return copy.deepcopy(DASHBOARD)


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """A configured customer."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Acme",
        unique_id=CUSTOMER,
        data={CONF_URL: URL, CONF_CUSTOMER_ID: CUSTOMER, CONF_API_KEY: KEY},
    )
