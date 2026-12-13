"""Follo Ren collection calendar integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import Address, FolloRenClient
from .coordinator import FolloRenCoordinator

PLATFORMS = [Platform.SENSOR, Platform.CALENDAR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up an address."""
    coordinator = FolloRenCoordinator(
        hass, FolloRenClient(async_get_clientsession(hass)), Address(**entry.data)
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload an address."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
