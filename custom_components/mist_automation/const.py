"""Constants for the Mist Automation integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "mist_automation"
HUB_NAME: Final = "ROC Automation Hub"

CONF_URL: Final = "url"
CONF_CUSTOMER_ID: Final = "customer_id"
CONF_API_KEY: Final = "api_key"
CONF_SCAN_INTERVAL: Final = "scan_interval"

DEFAULT_URL: Final = "https://mistautomation.conceptforge.tech"
# The hub caches figures for 60 s and asks for polling every 5 minutes, at most once a minute.
DEFAULT_SCAN_INTERVAL: Final = 300
MIN_SCAN_INTERVAL: Final = 60
MAX_SCAN_INTERVAL: Final = 3600

API_VERSION: Final = 1
