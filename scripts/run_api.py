"""Run the API with a psycopg-compatible event loop on Windows."""

import asyncio
import sys

import uvicorn

if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    from mentoros.core.config import get_settings

    settings = get_settings()
    # loop="none" preserves the platform policy selected above.
    uvicorn.run("mentoros.main:app", host=settings.app_host, port=settings.app_port, loop="none")
