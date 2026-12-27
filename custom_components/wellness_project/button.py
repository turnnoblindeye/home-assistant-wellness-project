"""Request a step snapshot without background polling."""

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DOMAIN, WellnessEntry, device_info

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: WellnessEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Set up the refresh button."""
    async_add_entities([RefreshStepsButton(entry)])


class RefreshStepsButton(ButtonEntity):
    """Refresh both step sensors, even after a previous read failed."""

    _attr_has_entity_name = True
    _attr_translation_key = "refresh_steps"

    def __init__(self, entry: WellnessEntry) -> None:
        """Connect the button to the same service as the sensors."""
        self._coordinator = entry.runtime_data
        self._attr_device_info = device_info(entry)
        self._attr_unique_id = f"{entry.entry_id}_refresh_steps"

    async def async_press(self) -> None:
        """Request one refresh and surface failures to the caller."""
        await self._coordinator.async_request_refresh()
        if not self._coordinator.last_update_success:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="refresh_failed"
            )
