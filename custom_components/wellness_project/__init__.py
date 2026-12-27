"""Read daily steps and the current step goal from Wellness Project."""

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.config_entry_oauth2_flow import (
    LocalOAuth2ImplementationWithPkce,
    OAuth2Session,
)
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

DOMAIN = "wellness_project"
NAME = "Wellness Project"
API = "https://wellnessproject.ai/api"
RESOURCE = f"{API}/mcp/read-only"
PLATFORMS = (Platform.BUTTON, Platform.SENSOR)
_LOGGER = logging.getLogger(__name__)

type WellnessEntry = ConfigEntry[DataUpdateCoordinator[dict]]


def oauth_client(hass: HomeAssistant, client_id: str) -> LocalOAuth2ImplementationWithPkce:
    """Use the same public client ID for the code exchange and future refreshes."""
    return LocalOAuth2ImplementationWithPkce(
        hass, DOMAIN, client_id, f"{API}/oauth/authorize", f"{API}/oauth/token"
    )


def device_info(entry: WellnessEntry) -> DeviceInfo:
    """Group the button and both sensors under one service."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        entry_type=DeviceEntryType.SERVICE,
        name=NAME,
        manufacturer=NAME,
        configuration_url="https://wellnessproject.ai/settings/devices",
    )


async def async_read_steps(session: OAuth2Session) -> dict:
    """Read the account's local day from the server's seven daily points."""
    async with asyncio.timeout(30):
        response = await session.async_request(
            "POST",
            RESOURCE,
            allow_redirects=False,
            headers={"Accept": "application/json, text/event-stream"},
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "show_chart",
                    "arguments": {"chart": "steps", "range": "7d"},
                },
            },
        )
        async with response:
            if response.status in (401, 403):
                raise ConfigEntryAuthFailed("Reconnect Wellness Project")
            if response.status != 200:
                raise UpdateFailed(f"Wellness Project returned HTTP {response.status}")
            try:
                payload = await response.json()
            except ValueError as err:
                raise UpdateFailed("Invalid Wellness Project response") from err

    # Never include server text, tokens or the rest of the week's data in state.
    try:
        result = payload["result"]
        if result.get("isError"):
            raise UpdateFailed("Wellness Project could not retrieve steps")
        chart = result["structuredContent"]
        if chart.get("kind") != "steps" or chart.get("range") != "7d":
            raise UpdateFailed("No step chart returned. Check your daily analysis limit.")
        (today,) = [point for point in chart["points"] if point["isToday"] is True]
        steps, goal = today["steps"], chart["target"]
        if any(value is not None and type(value) not in (int, float) for value in (steps, goal)):
            raise ValueError
        return {"date": today["date"], "steps": steps, "goal": goal}
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        raise UpdateFailed("Unexpected Wellness Project step data") from err


async def async_setup_entry(hass: HomeAssistant, entry: WellnessEntry) -> bool:
    """Set up on-demand reads. Each refresh can use a daily analysis."""
    client = oauth_client(hass, entry.data["client_id"])
    session = OAuth2Session(hass, entry, client)
    entry.runtime_data = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name=NAME,
        config_entry=entry,
        update_method=lambda: async_read_steps(session),
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WellnessEntry) -> bool:
    """Unload the entities and release their coordinator listeners."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
