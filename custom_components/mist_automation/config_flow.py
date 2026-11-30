"""Config flow for Mist Automation."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    HubAuthError,
    HubClient,
    HubError,
    HubRateLimitError,
    is_api_key,
    normalize_customer_id,
    normalize_url,
)
from .const import (
    API_VERSION,
    CONF_API_KEY,
    CONF_CUSTOMER_ID,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_URL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


async def _check(
    hass: HomeAssistant, url: str, customer_id: str, api_key: str
) -> tuple[dict[str, str], dict[str, Any] | None]:
    """Validate the input against the hub. Returns (errors, cleaned data)."""
    try:
        clean_url = normalize_url(url)
    except ValueError:
        return {CONF_URL: "invalid_url"}, None
    try:
        clean_id = normalize_customer_id(customer_id)
    except ValueError:
        return {CONF_CUSTOMER_ID: "invalid_customer_id"}, None
    if not is_api_key(api_key):
        return {CONF_API_KEY: "invalid_api_key"}, None
    client = HubClient(async_get_clientsession(hass), clean_url, clean_id, api_key)
    try:
        dashboard = await client.get_dashboard()
    except HubAuthError:
        return {"base": "invalid_auth"}, None
    except HubRateLimitError:
        return {"base": "rate_limited"}, None
    except HubError:
        return {"base": "cannot_connect"}, None
    except Exception:
        _LOGGER.exception("Unexpected error checking the hub")
        return {"base": "unknown"}, None
    if int(dashboard.get("api_version") or 0) != API_VERSION:
        return {"base": "unsupported_version"}, None
    return {}, {
        CONF_URL: clean_url,
        CONF_CUSTOMER_ID: clean_id,
        CONF_API_KEY: api_key.strip(),
        "title": str(dashboard["customer"].get("name") or "Mist Automation"),
    }


class MistAutomationConfigFlow(ConfigFlow, domain=DOMAIN):
    """Connect Home Assistant to one hub customer."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the hub address, customer ID and API key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, data = await _check(
                self.hass,
                user_input[CONF_URL],
                user_input[CONF_CUSTOMER_ID],
                user_input[CONF_API_KEY],
            )
            if data:
                # One entry per customer, as the hub's API guide asks.
                await self.async_set_unique_id(data[CONF_CUSTOMER_ID])
                self._abort_if_unique_id_configured()
                title = data.pop("title")
                return self.async_create_entry(title=title, data=data)
        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=DEFAULT_URL): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.URL)
                ),
                vol.Required(CONF_CUSTOMER_ID): TextSelector(),
                vol.Required(CONF_API_KEY): KEY_SELECTOR,
            }
        )
        suggested = {k: v for k, v in (user_input or {}).items() if k != CONF_API_KEY}
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The hub stopped accepting the key."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new key for the same customer."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, data = await _check(
                self.hass,
                entry.data[CONF_URL],
                entry.data[CONF_CUSTOMER_ID],
                user_input[CONF_API_KEY],
            )
            if data:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_KEY: data[CONF_API_KEY]}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): KEY_SELECTOR}),
            description_placeholders={"name": entry.title, "url": entry.data[CONF_URL]},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the hub address or key for the same customer."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, data = await _check(
                self.hass,
                user_input[CONF_URL],
                entry.data[CONF_CUSTOMER_ID],
                user_input[CONF_API_KEY],
            )
            if data:
                data.pop("title")
                return self.async_update_reload_and_abort(entry, data_updates=data)
        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=entry.data[CONF_URL]): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.URL)
                ),
                vol.Required(CONF_API_KEY): KEY_SELECTOR,
            }
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=schema,
            description_placeholders={"name": entry.title},
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Options."""
        return MistAutomationOptionsFlow()


class MistAutomationOptionsFlow(OptionsFlow):
    """How often to poll the hub."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the options."""
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])}
            )
        current = self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SCAN_INTERVAL, default=current): NumberSelector(
                        NumberSelectorConfig(
                            min=MIN_SCAN_INTERVAL,
                            max=MAX_SCAN_INTERVAL,
                            step=30,
                            unit_of_measurement="s",
                            mode=NumberSelectorMode.BOX,
                        )
                    )
                }
            ),
        )
