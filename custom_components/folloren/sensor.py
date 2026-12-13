"""Sensors for the next collection date per fraction."""

from datetime import date

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import callback
from homeassistant.util import dt as dt_util

from .entity import FolloRenEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coordinator = entry.runtime_data
    added: set[int] = set()

    @callback
    def add_new_fractions() -> None:
        new_ids = set(coordinator.data) - added
        if new_ids:
            added.update(new_ids)
            async_add_entities(FolloRenSensor(coordinator, fraction_id) for fraction_id in sorted(new_ids))

    add_new_fractions()
    entry.async_on_unload(coordinator.async_add_listener(add_new_fractions))


class FolloRenSensor(FolloRenEntity, SensorEntity):
    """The next collection date for a fraction."""

    _attr_device_class = SensorDeviceClass.DATE
    _attr_icon = "mdi:trash-can-outline"

    def __init__(self, coordinator, fraction_id: int) -> None:
        super().__init__(coordinator)
        self._fraction_id = fraction_id
        self._name = coordinator.data[fraction_id].name
        self._attr_unique_id = f"{coordinator.address.unique_id}-{fraction_id}"

    @property
    def name(self) -> str:
        fraction = self.coordinator.data.get(self._fraction_id)
        return fraction.name if fraction else self._name

    @property
    def native_value(self) -> date | None:
        fraction = self.coordinator.data.get(self._fraction_id)
        if fraction is None:
            return None
        today = dt_util.now().date()
        return next((day for day in fraction.dates if day >= today), None)
