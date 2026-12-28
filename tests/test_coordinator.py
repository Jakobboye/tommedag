"""Verify that coordinator failures are propagated to Home Assistant."""

import asyncio
from datetime import date, datetime, timedelta
import importlib.util
from pathlib import Path
import sys
import types

import pytest


def test_scheduled_refresh_is_daily():
    path = Path(__file__).parents[1] / "custom_components" / "folloren" / "const.py"
    spec = importlib.util.spec_from_file_location("folloren_const", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.UPDATE_INTERVAL == timedelta(days=1)


@pytest.fixture
def coordinator_module(monkeypatch, api):
    root = Path(__file__).parents[1] / "custom_components" / "folloren"
    modules = {}
    for name in (
        "homeassistant", "homeassistant.core", "homeassistant.helpers",
        "homeassistant.helpers.update_coordinator", "homeassistant.util",
        "homeassistant.util.dt", "test_coordinator", "test_coordinator.const",
    ):
        module = types.ModuleType(name)
        modules[name] = module
        monkeypatch.setitem(sys.modules, name, module)

    modules["test_coordinator"].__path__ = [str(root)]
    monkeypatch.setitem(sys.modules, "test_coordinator.api", api)
    modules["test_coordinator.const"].DOMAIN = "folloren"
    modules["test_coordinator.const"].UPDATE_INTERVAL = None
    modules["homeassistant.core"].HomeAssistant = object
    modules["homeassistant.util.dt"].now = lambda: datetime(2026, 12, 13, 12)
    modules["homeassistant.util"].dt = modules["homeassistant.util.dt"]

    class DataUpdateCoordinator:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, *args, **kwargs):
            pass

    class UpdateFailed(Exception):
        pass

    update = modules["homeassistant.helpers.update_coordinator"]
    update.DataUpdateCoordinator = DataUpdateCoordinator
    update.UpdateFailed = UpdateFailed
    spec = importlib.util.spec_from_file_location(
        "test_coordinator.coordinator", root / "coordinator.py"
    )
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


def test_coordinator_preserves_empty_schedule(coordinator_module):
    class Client:
        async def collections(self, address, today):
            assert address == "address"
            assert today == date(2026, 12, 13)
            return {}

    coordinator = coordinator_module.FolloRenCoordinator(None, Client(), "address")
    assert asyncio.run(coordinator._async_update_data()) == {}


def test_coordinator_reports_service_failure(coordinator_module, api):
    class Client:
        async def collections(self, address, today):
            raise api.FolloRenError("Collection service unavailable")

    coordinator = coordinator_module.FolloRenCoordinator(None, Client(), "address")
    with pytest.raises(coordinator_module.UpdateFailed, match="Collection service unavailable"):
        asyncio.run(coordinator._async_update_data())
