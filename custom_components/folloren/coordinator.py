"""Update coordinator for Follo Ren."""

import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import Address, FolloRenClient, FolloRenError, Fraction
from .const import DOMAIN, UPDATE_INTERVAL

LOGGER = logging.getLogger(__name__)


class FolloRenCoordinator(DataUpdateCoordinator[dict[int, Fraction]]):
    """Fetch one address's schedule."""

    def __init__(self, hass: HomeAssistant, client: FolloRenClient, address: Address) -> None:
        super().__init__(hass, LOGGER, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self.client = client
        self.address = address

    async def _async_update_data(self) -> dict[int, Fraction]:
        try:
            return await self.client.collections(self.address, dt_util.now().date())
        except FolloRenError as err:
            raise UpdateFailed(str(err)) from err
