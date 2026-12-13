"""UI configuration for Follo Ren."""

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import Address, FolloRenClient, FolloRenError
from .const import DOMAIN


class FolloRenConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up a collection address."""

    VERSION = 1

    def __init__(self) -> None:
        self._addresses: dict[str, Address] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            term = user_input["address"].strip()
            if not term:
                errors["base"] = "no_results"
            else:
                try:
                    addresses = await FolloRenClient(async_get_clientsession(self.hass)).search(term)
                except FolloRenError:
                    errors["base"] = "cannot_connect"
                else:
                    if addresses:
                        self._addresses = {address.unique_id: address for address in addresses}
                        return await self.async_step_select()
                    errors["base"] = "no_results"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required("address"): str}),
            errors=errors,
        )

    async def async_step_select(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            address = self._addresses[user_input["address"]]
            await self.async_set_unique_id(address.unique_id)
            self._abort_if_unique_id_configured()
            today = dt_util.now().date()
            try:
                collections = await FolloRenClient(async_get_clientsession(self.hass)).collections(
                    address, today
                )
            except FolloRenError:
                errors["base"] = "cannot_connect"
            else:
                if any(day >= today for fraction in collections.values() for day in fraction.dates):
                    return self.async_create_entry(title=address.label, data=address.as_dict())
                errors["base"] = "no_collections"
        return self.async_show_form(
            step_id="select",
            data_schema=vol.Schema(
                {vol.Required("address"): vol.In({key: value.label for key, value in self._addresses.items()})}
            ),
            errors=errors,
        )
