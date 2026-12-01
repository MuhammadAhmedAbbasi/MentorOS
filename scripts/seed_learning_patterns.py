"""Install four Day 8 authored pattern exercises and their misconception catalog entries."""

import asyncio

from mentoros.domains.assessment.seed import seed_error_pattern_exercises
from mentoros.infrastructure.database.engine import dispose_engine, get_sessionmaker


async def main() -> None:
    try:
        async with get_sessionmaker()() as session, session.begin():
            count = await seed_error_pattern_exercises(session)
        print(f"Ensured {count} authored misconception-pattern exercises")
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
