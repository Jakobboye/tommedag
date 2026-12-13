"""Calendar of collection dates."""

from datetime import datetime, time, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.util import dt as dt_util

from .entity import FolloRenEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([FolloRenCalendar(entry.runtime_data)])


class FolloRenCalendar(FolloRenEntity, CalendarEntity):
    """Read-only calendar for a collection address."""

    _attr_translation_key = "collections"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address.unique_id}-calendar"

    def _events(self) -> list[CalendarEvent]:
        return sorted(
            (
                CalendarEvent(
                    start=day,
                    end=day + timedelta(days=1),
                    summary=fraction.name,
                    uid=f"{self.coordinator.address.unique_id}-{fraction.id}-{day.isoformat()}",
                )
                for fraction in self.coordinator.data.values()
                for day in fraction.dates
            ),
            key=lambda event: (event.start, event.summary),
        )

    @property
    def event(self) -> CalendarEvent | None:
        today = dt_util.now().date()
        return next((event for event in self._events() if event.end > today), None)

    async def async_get_events(self, hass, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        return [
            event for event in self._events()
            if datetime.combine(event.end, time.min, tzinfo=dt_util.DEFAULT_TIME_ZONE) > start_date
            and datetime.combine(event.start, time.min, tzinfo=dt_util.DEFAULT_TIME_ZONE) < end_date
        ]
