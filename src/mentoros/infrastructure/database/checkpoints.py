"""Official PostgreSQL saver sharing the session transaction, with restricted deserialization."""

from functools import lru_cache
from typing import Any, cast

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg import AsyncConnection as PsycopgConnection
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from mentoros.core.config import get_settings

# Only application-owned snapshot/decision types may be reconstructed. Pickle is disabled.
_ALLOWED_TYPES = [
    ("mentoros.domains.tutoring.schemas.decisions", name)
    for name in ("Decision", "DiagnosticSignal", "Intent", "Route", "TeachingAction")
] + [
    ("mentoros.domains.tutoring.services.context", name)
    for name in (
        "LearningContext", "MasteryEvidence", "PrerequisiteContext",
        "MisconceptionEvidence", "RecentMessage",
    )
]


@lru_cache
def get_checkpoint_engine() -> AsyncEngine:
    settings = get_settings()
    return create_async_engine(
        make_url(settings.database_url).set(drivername="postgresql+psycopg"),
        pool_size=settings.database_pool_size, max_overflow=settings.database_max_overflow,
        pool_pre_ping=True,
    )


async def transactional_saver(connection: AsyncConnection) -> AsyncPostgresSaver:
    # All statements use the same physical connection and outer transaction as messages.
    await connection.exec_driver_sql("SET LOCAL search_path TO mentoros_checkpoints, public")
    raw = await connection.get_raw_connection()
    saver = AsyncPostgresSaver(
        cast(PsycopgConnection[dict[str, Any]], raw.driver_connection),
        serde=JsonPlusSerializer(
            pickle_fallback=False, allowed_msgpack_modules=_ALLOWED_TYPES,
            allowed_json_modules=_ALLOWED_TYPES,
        ),
    )
    # Use the saver's nested transaction path, without pipeline mode on a SQLAlchemy-owned connection.
    saver.supports_pipeline = False
    return saver


async def dispose_checkpoint_engine() -> None:
    if get_checkpoint_engine.cache_info().currsize:
        await get_checkpoint_engine().dispose()
        get_checkpoint_engine.cache_clear()
