"""Polls the ROC Automation Hub's dashboard API for one customer."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import HubAuthError, HubClient, HubError
from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)

type MistConfigEntry = ConfigEntry[MistCoordinator]


class MistCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetches the dashboard figures."""

    config_entry: MistConfigEntry

    def __init__(self, hass: HomeAssistant, entry: MistConfigEntry, client: HubClient) -> None:
        """Set up the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.client.get_dashboard()
        except HubAuthError as err:
            # Stop polling and ask for a new key, as the hub's API guide says.
            raise ConfigEntryAuthFailed(str(err)) from err
        except HubError as err:
            # 429/503: keep the last values and wait as long as the hub asked.
            raise UpdateFailed(str(err), retry_after=err.retry_after) from err
