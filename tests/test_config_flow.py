"""Exercise address setup with Home Assistant flow doubles."""

import asyncio
from datetime import date, datetime
import importlib.util
from pathlib import Path
import sys
import types

import pytest


@pytest.fixture
def flow_module(monkeypatch, api):
    root = Path(__file__).parents[1] / "custom_components" / "folloren"
    modules = {}
    for name in (
        "voluptuous", "homeassistant", "homeassistant.config_entries",
        "homeassistant.helpers", "homeassistant.helpers.aiohttp_client",
        "homeassistant.util", "homeassistant.util.dt", "test_flow",
        "test_flow.const",
    ):
        module = types.ModuleType(name)
        modules[name] = module
        monkeypatch.setitem(sys.modules, name, module)

    modules["test_flow"].__path__ = [str(root)]
    monkeypatch.setitem(sys.modules, "test_flow.api", api)
    modules["test_flow.const"].DOMAIN = "folloren"
    vol = modules["voluptuous"]
    vol.Schema = lambda value: value
    vol.Required = lambda value: value
    vol.In = lambda value: value
    modules["homeassistant.helpers.aiohttp_client"].async_get_clientsession = lambda hass: None
    modules["homeassistant.util.dt"].now = lambda: datetime(2026, 12, 13, 12)
    modules["homeassistant.util"].dt = modules["homeassistant.util.dt"]

    class ConfigFlow:
        def __init_subclass__(cls, **kwargs):
            super().__init_subclass__()

        async def async_set_unique_id(self, unique_id):
            self.unique_id = unique_id

        def _abort_if_unique_id_configured(self):
            if self.unique_id in self.configured:
                raise ValueError("already_configured")

        def async_show_form(self, **kwargs):
            return {"type": "form", **kwargs}

        def async_create_entry(self, **kwargs):
            return {"type": "create_entry", **kwargs}

    modules["homeassistant.config_entries"].ConfigFlow = ConfigFlow
    modules["homeassistant"].config_entries = modules["homeassistant.config_entries"]
    spec = importlib.util.spec_from_file_location("test_flow.config_flow", root / "config_flow.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


def test_search_select_and_multiple_address_identity(flow_module, api, monkeypatch):
    address = api.Address("3218", "123", "Testveien", "1A", "Testveien 1A, Ås")

    class Client:
        def __init__(self, session):
            pass

        async def search(self, term):
            assert term == "Testveien"
            return [address]

        async def collections(self, selected, today):
            assert selected == address and today == date(2026, 12, 13)
            return {1: api.Fraction(1, "Papir", (today,))}

    monkeypatch.setattr(flow_module, "FolloRenClient", Client)
    flow = flow_module.FolloRenConfigFlow()
    flow.hass = object()
    flow.configured = {"3218-123-2"}
    result = asyncio.run(flow.async_step_user({"address": " Testveien "}))
    assert result["step_id"] == "select"
    result = asyncio.run(flow.async_step_select({"address": address.unique_id}))
    assert result["type"] == "create_entry"
    assert result["data"] == address.as_dict()
    flow.configured.add(address.unique_id)
    with pytest.raises(ValueError, match="already_configured"):
        asyncio.run(flow.async_step_select({"address": address.unique_id}))


@pytest.mark.parametrize("behavior,error", [
    ("empty_search", "no_results"),
    ("network", "cannot_connect"),
    ("no_future_dates", "no_collections"),
])
def test_setup_reports_distinct_errors(flow_module, api, monkeypatch, behavior, error):
    address = api.Address("3218", "123", "Testveien", "1", "Testveien 1, Ås")

    class Client:
        def __init__(self, session):
            pass

        async def search(self, term):
            if behavior == "network":
                raise api.FolloRenError("offline")
            return [] if behavior == "empty_search" else [address]

        async def collections(self, selected, today):
            return {1: api.Fraction(1, "Papir", (date(2026, 12, 12),))}

    monkeypatch.setattr(flow_module, "FolloRenClient", Client)
    flow = flow_module.FolloRenConfigFlow()
    flow.hass = object()
    flow.configured = set()
    result = asyncio.run(flow.async_step_user({"address": "Testveien"}))
    if behavior == "no_future_dates":
        result = asyncio.run(flow.async_step_select({"address": address.unique_id}))
    assert result["errors"]["base"] == error
