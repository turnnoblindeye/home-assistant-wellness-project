"""Display the most recent Wellness Project step snapshot."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import WellnessEntry, device_info

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: WellnessEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Create both sensors from one read."""
    async_add_entities(StepSensor(entry, key) for key in ("steps", "goal"))


class StepSensor(CoordinatorEntity, SensorEntity):
    """A daily step count or goal as of the last refresh."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = "steps"

    def __init__(self, entry: WellnessEntry, key: str) -> None:
        """Associate this value with the linked service."""
        super().__init__(entry.runtime_data)
        self._attr_device_info = device_info(entry)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key

    @property
    def native_value(self) -> int | float | None:
        """Keep missing values unknown, including an unset goal."""
        if (data := self.coordinator.data_or_none) is None:
            return None
        return data[self.translation_key]

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        """Distinguish a previous day's snapshot from today's reading."""
        if (data := self.coordinator.data_or_none) is None:
            return None
        return {"measurement_date": data["date"]}
