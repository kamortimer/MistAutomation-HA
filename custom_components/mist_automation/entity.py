"""Base entity for Mist Automation."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, HUB_NAME
from .coordinator import MistCoordinator


class MistEntity(CoordinatorEntity[MistCoordinator]):
    """An entity of one hub customer; all of a customer's sensors share one device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: MistCoordinator, key: str) -> None:
        """Set the unique id and device."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        customer_id = entry.unique_id or entry.entry_id
        self._attr_unique_id = f"{customer_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, customer_id)},
            name=entry.title,
            manufacturer="Roc Technologies",
            model=HUB_NAME,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=coordinator.client.url,
        )
