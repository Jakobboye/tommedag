"""Load the standalone client when Home Assistant is not installed."""

import importlib.util
from pathlib import Path
import sys
import types

import pytest


@pytest.fixture(scope="session")
def api():
    if "aiohttp" not in sys.modules:
        try:
            import aiohttp  # noqa: F401
        except ModuleNotFoundError:
            aiohttp = types.ModuleType("aiohttp")
            aiohttp.ClientError = type("ClientError", (Exception,), {})
            aiohttp.ClientSession = object
            aiohttp.ClientTimeout = lambda **kwargs: kwargs
            sys.modules["aiohttp"] = aiohttp
    path = Path(__file__).parents[1] / "custom_components" / "folloren" / "api.py"
    spec = importlib.util.spec_from_file_location("folloren_api", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module
