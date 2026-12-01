import asyncio
import sys


def pytest_asyncio_loop_factories(config, item):
    if sys.platform == "win32":
        return {"selector": asyncio.SelectorEventLoop}
    return {"default": asyncio.new_event_loop}


def pytest_configure(config):
    config.addinivalue_line("markers", "asyncio(loop_factories): platform-compatible asyncio loop")


pytest_plugins = ["tests.database_fixtures", "tests.session_fixtures"]
