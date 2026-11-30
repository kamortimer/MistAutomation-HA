"""Mist Automation: ROC Automation Hub dashboard figures in Home Assistant."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import HubClient
from .const import CONF_API_KEY, CONF_CUSTOMER_ID, CONF_URL
from .coordinator import MistConfigEntry, MistCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: MistConfigEntry) -> bool:
    """Set up one hub customer."""
    client = HubClient(
        async_get_clientsession(hass),
        entry.data[CONF_URL],
        entry.data[CONF_CUSTOMER_ID],
        entry.data[CONF_API_KEY],
    )
    coordinator = MistCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: MistConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: MistConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
