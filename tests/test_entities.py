"""Exercise sensor and calendar behavior with minimal Home Assistant doubles."""

import asyncio
from dataclasses import dataclass
from datetime import date, datetime
import importlib.util
from pathlib import Path
import sys
import types
from zoneinfo import ZoneInfo

import pytest


@pytest.fixture
def entities(monkeypatch, api):
    root = Path(__file__).parents[1] / "custom_components" / "folloren"
    modules = {}
    for name in (
        "homeassistant", "homeassistant.core", "homeassistant.components",
        "homeassistant.components.sensor", "homeassistant.components.calendar",
        "homeassistant.helpers", "homeassistant.helpers.device_registry",
        "homeassistant.helpers.event", "homeassistant.helpers.update_coordinator",
        "homeassistant.util", "homeassistant.util.dt", "test_folloren",
        "test_folloren.coordinator", "test_folloren.const",
    ):
        module = types.ModuleType(name)
        modules[name] = module
        monkeypatch.setitem(sys.modules, name, module)

    modules["test_folloren"].__path__ = [str(root)]
    modules["test_folloren.coordinator"].FolloRenCoordinator = object
    modules["test_folloren.const"].DOMAIN = "folloren"
    modules["homeassistant.core"].callback = lambda function: function
    modules["homeassistant.helpers.device_registry"].DeviceInfo = dict
    modules["homeassistant.helpers.event"].async_track_time_change = lambda *args, **kwargs: lambda: None
    dt = modules["homeassistant.util.dt"]
    dt.DEFAULT_TIME_ZONE = ZoneInfo("Europe/Oslo")
    dt.current = datetime(2026, 12, 13, 12, tzinfo=dt.DEFAULT_TIME_ZONE)
    dt.now = lambda: dt.current
    modules["homeassistant.util"].dt = dt

    class CoordinatorEntity:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, coordinator):
            self.coordinator = coordinator

    modules["homeassistant.helpers.update_coordinator"].CoordinatorEntity = CoordinatorEntity
    modules["homeassistant.components.sensor"].SensorEntity = type("SensorEntity", (), {})
    modules["homeassistant.components.sensor"].SensorDeviceClass = types.SimpleNamespace(DATE="date")
    modules["homeassistant.components.calendar"].CalendarEntity = type("CalendarEntity", (), {})

    @dataclass
    class CalendarEvent:
        start: date
        end: date
        summary: str
        uid: str

    modules["homeassistant.components.calendar"].CalendarEvent = CalendarEvent

    def load(name):
        spec = importlib.util.spec_from_file_location(f"test_folloren.{name}", root / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        return module

    load("entity")
    return types.SimpleNamespace(sensor=load("sensor"), calendar=load("calendar"), dt=dt, api=api)


def test_sensor_rolls_forward_at_local_midnight(entities):
    fraction = entities.api.Fraction(1, "Papir", (date(2026, 12, 13), date(2026, 12, 20)))
    coordinator = types.SimpleNamespace(data={1: fraction}, address=types.SimpleNamespace(unique_id="address"))
    sensor = entities.sensor.FolloRenSensor(coordinator, 1)
    assert sensor.native_value == date(2026, 12, 13)
    entities.dt.current = datetime(2026, 12, 14, 0, 0, tzinfo=entities.dt.DEFAULT_TIME_ZONE)
    assert sensor.native_value == date(2026, 12, 20)
    coordinator.data = {}
    assert sensor.native_value is None


def test_calendar_includes_simultaneous_events_and_dst_boundaries(entities):
    fractions = {
        1: entities.api.Fraction(1, "Papir", (date(2027, 3, 28),)),
        2: entities.api.Fraction(2, "Matavfall", (date(2027, 3, 28),)),
    }
    coordinator = types.SimpleNamespace(data=fractions, address=types.SimpleNamespace(unique_id="address"))
    calendar = entities.calendar.FolloRenCalendar(coordinator)
    zone = entities.dt.DEFAULT_TIME_ZONE
    events = asyncio.run(calendar.async_get_events(
        None, datetime(2027, 3, 28, 12, tzinfo=zone), datetime(2027, 3, 29, 0, tzinfo=zone)
    ))
    assert [event.summary for event in events] == ["Matavfall", "Papir"]
    assert all(event.start == date(2027, 3, 28) and event.end == date(2027, 3, 29) for event in events)
    assert len({event.uid for event in events}) == 2
    no_events = asyncio.run(calendar.async_get_events(
        None, datetime(2027, 3, 29, 0, tzinfo=zone), datetime(2027, 3, 30, 0, tzinfo=zone)
    ))
    assert no_events == []


def test_new_fraction_creates_sensor_on_update(entities):
    listeners = []
    added = []
    coordinator = types.SimpleNamespace(
        data={1: entities.api.Fraction(1, "Papir", ())},
        address=types.SimpleNamespace(unique_id="address"),
        async_add_listener=lambda listener: listeners.append(listener) or (lambda: None),
    )
    entry = types.SimpleNamespace(runtime_data=coordinator, async_on_unload=lambda unsub: None)
    asyncio.run(entities.sensor.async_setup_entry(None, entry, lambda items: added.extend(items)))
    coordinator.data[2] = entities.api.Fraction(2, "Matavfall", ())
    listeners[0]()
    listeners[0]()
    assert [sensor._fraction_id for sensor in added] == [1, 2]
