"""Sensors for the hub's customer dashboard figures (last 7 days, Wi-Fi now, projections)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfEnergy, UnitOfMass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import MistConfigEntry, MistCoordinator
from .entity import MistEntity

# One coordinator does all the polling.
PARALLEL_UPDATES = 0

Data = dict[str, Any]

# Units for the hub's CO2 equivalent types (co2-equivalents.ts).
EQUIVALENT_UNITS = {"trees": "trees", "cars": "cars", "smartphones": "charges"}


def _get(data: Data, *path: str) -> Any:
    """Read a nested value; None when any level is missing."""
    value: Any = data
    for key in path:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _currency(data: Data) -> str:
    return str(data.get("currency") or "GBP")


def _latest_peak(data: Data) -> Any:
    trend = data.get("client_trend") or []
    return trend[-1].get("peak_clients") if trend and isinstance(trend[-1], dict) else None


@dataclass(frozen=True, kw_only=True)
class MistSensorDescription(SensorEntityDescription):
    """A dashboard figure."""

    value: Callable[[Data], Any]
    unit: Callable[[Data], str | None] | None = None
    attributes: Callable[[Data], dict[str, Any]] | None = None


def _energy(key: str, *path: str, state_class: SensorStateClass | None, **kw: Any):
    return MistSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        state_class=state_class,
        value=lambda d: _get(d, *path),
        **kw,
    )


def _money(key: str, *path: str, state_class: SensorStateClass | None, **kw: Any):
    return MistSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.MONETARY,
        state_class=state_class,
        suggested_display_precision=2,
        value=lambda d: _get(d, *path),
        unit=_currency,
        **kw,
    )


def _co2(key: str, *path: str, state_class: SensorStateClass | None, **kw: Any):
    return MistSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.WEIGHT,
        native_unit_of_measurement=UnitOfMass.KILOGRAMS,
        state_class=state_class,
        value=lambda d: _get(d, *path),
        **kw,
    )


TOTAL = SensorStateClass.TOTAL

# Follows "Suggested Home Assistant mapping" in the hub's docs/dashboard-api.md.
SENSORS: tuple[MistSensorDescription, ...] = (
    _energy("energy_used", "power", "used_kwh", state_class=TOTAL),
    _money("energy_cost", "power", "used_cost", state_class=TOTAL),
    _energy(
        "energy_saved",
        "power",
        "saved_kwh",
        state_class=TOTAL,
        attributes=lambda d: {"has_baseline": _get(d, "power", "has_baseline")},
    ),
    _money("money_saved", "power", "saved_cost", state_class=TOTAL),
    _co2("co2_saved", "power", "saved_co2_kg", state_class=TOTAL),
    _energy(
        "potential_energy",
        "potential_savings",
        "kwh",
        state_class=TOTAL,
        attributes=lambda d: {"estimate": True},
    ),
    _money("potential_cost", "potential_savings", "cost", state_class=TOTAL),
    _co2("potential_co2", "potential_savings", "co2_kg", state_class=TOTAL),
    _energy(
        "projected_energy",
        "projected",
        "month_kwh",
        state_class=None,
        attributes=lambda d: {"based_on_hours": _get(d, "projected", "based_on_hours")},
    ),
    _money("projected_cost", "projected", "month_cost", state_class=None),
    _co2("projected_co2", "projected", "month_co2_kg", state_class=None),
    MistSensorDescription(
        key="co2_equivalent",
        translation_key="co2_equivalent",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value=lambda d: _get(d, "co2_equivalent", "value"),
        unit=lambda d: EQUIVALENT_UNITS.get(str(_get(d, "co2_equivalent", "type"))),
        attributes=lambda d: {
            "type": _get(d, "co2_equivalent", "type"),
            "label": _get(d, "co2_equivalent", "label"),
            "saved_co2_kg": _get(d, "co2_equivalent", "saved_co2_kg"),
        },
    ),
    MistSensorDescription(
        key="wifi_clients",
        translation_key="wifi_clients",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: _get(d, "wifi", "total_clients"),
        attributes=lambda d: {
            "counted_at": _get(d, "wifi", "counted_at"),
            "floors": _get(d, "wifi", "floors") or [],
        },
    ),
    MistSensorDescription(
        key="busiest_floor",
        translation_key="busiest_floor",
        value=lambda d: _get(d, "wifi", "busiest_floor", "name"),
        attributes=lambda d: {"clients": _get(d, "wifi", "busiest_floor", "clients")},
    ),
    MistSensorDescription(
        key="busiest_network",
        translation_key="busiest_network",
        value=lambda d: _get(d, "wifi", "busiest_network", "ssid"),
        attributes=lambda d: {"clients": _get(d, "wifi", "busiest_network", "clients")},
    ),
    MistSensorDescription(
        key="peak_clients_today",
        translation_key="peak_clients_today",
        state_class=SensorStateClass.MEASUREMENT,
        value=_latest_peak,
        attributes=lambda d: {"trend": d.get("client_trend") or []},
    ),
    MistSensorDescription(
        key="price_per_kwh",
        translation_key="price_per_kwh",
        entity_category=EntityCategory.DIAGNOSTIC,
        suggested_display_precision=3,
        value=lambda d: d.get("price_per_kwh"),
        unit=lambda d: f"{_currency(d)}/{UnitOfEnergy.KILO_WATT_HOUR}",
    ),
    MistSensorDescription(
        key="figures_updated",
        translation_key="figures_updated",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda d: _timestamp(d.get("generated_at")),
        attributes=lambda d: {"period": d.get("period")},
    ),
)


def _timestamp(raw: Any) -> datetime | None:
    return dt_util.parse_datetime(raw) if isinstance(raw, str) else None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MistConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(MistSensor(coordinator, desc) for desc in SENSORS)


class MistSensor(MistEntity, SensorEntity):
    """One dashboard figure."""

    entity_description: MistSensorDescription

    def __init__(self, coordinator: MistCoordinator, description: MistSensorDescription) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description
        # Fixed entity IDs, so the example dashboard works as is. A second customer gets "_2" etc.
        self.entity_id = f"sensor.mist_automation_{description.key}"

    @property
    def native_value(self) -> Any:
        """The figure."""
        return self.entity_description.value(self.coordinator.data)

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Unit, which for money follows the hub's currency."""
        if self.entity_description.unit:
            return self.entity_description.unit(self.coordinator.data)
        return self.entity_description.native_unit_of_measurement

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Extra detail."""
        if self.entity_description.attributes:
            return self.entity_description.attributes(self.coordinator.data)
        return None
