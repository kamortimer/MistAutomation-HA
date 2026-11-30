"""The example dashboard only uses entities the integration creates, and its templates render."""

from __future__ import annotations

from pathlib import Path
import re

from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
import yaml

from homeassistant.core import HomeAssistant
from homeassistant.helpers.template import Template

from .conftest import DASHBOARD, DASHBOARD_URL

DASHBOARD_FILE = Path(__file__).parents[1] / "dashboards" / "mist_automation.yaml"


def _markdown(node) -> list[str]:
    if isinstance(node, dict):
        found = [node["content"]] if node.get("type") == "markdown" else []
        return found + [m for v in node.values() for m in _markdown(v)]
    if isinstance(node, list):
        return [m for v in node for m in _markdown(v)]
    return []


async def test_dashboard(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    aioclient_mock.get(DASHBOARD_URL, json=DASHBOARD)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    text = DASHBOARD_FILE.read_text()
    for entity_id in set(re.findall(r"sensor\.mist_automation_\w+", text)):
        assert hass.states.get(entity_id) is not None, entity_id

    rendered = [
        Template(content, hass).async_render(parse_result=False)
        for content in _markdown(yaml.safe_load(text))
    ]
    floors = next(r for r in rendered if "| Floor | Clients |" in r)
    assert floors.index("| First | 12 |") < floors.index("| Ground | 8 |")
    assert "trees planted" in rendered[0]
