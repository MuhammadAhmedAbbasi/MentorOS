"""Install the authored Day 6 math exercises after migrations and curriculum seeding."""

import asyncio

from mentoros.domains.assessment.seed import seed_mathematics_exercises
from mentoros.infrastructure.database.engine import dispose_engine, get_sessionmaker


async def main() -> None:
    try:
        async with get_sessionmaker()() as session, session.begin():
            count = await seed_mathematics_exercises(session)
        print(f"Ensured {count} authored mathematics exercises")
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
