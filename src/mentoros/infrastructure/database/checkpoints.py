"""Official PostgreSQL saver sharing the session transaction, with restricted deserialization."""

from collections.abc import Sequence
from functools import lru_cache
from typing import Any, cast

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import ChannelVersions, Checkpoint, CheckpointMetadata
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg import AsyncConnection as PsycopgConnection
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from mentoros.core.config import get_settings

# Only application-owned snapshot/decision types may be reconstructed. Pickle is disabled.
_ALLOWED_TYPES = [
    ("mentoros.domains.assessment.schemas", "AssessmentRecord"),
] + [
    ("mentoros.domains.tutoring.schemas.decisions", name)
    for name in ("Decision", "DiagnosticSignal", "Intent", "Route", "TeachingAction")
] + [
    ("mentoros.domains.tutoring.services.context", name)
    for name in (
        "LearningContext", "MasteryEvidence", "PrerequisiteContext",
        "MisconceptionEvidence", "RecentMessage",
    )
]

_TRANSIENT_CHANNELS = frozenset({"student_message", "context"})


class PrivacyFilteredPostgresSaver(AsyncPostgresSaver):
    """Persist workflow continuity while keeping conversation text in the message store only."""

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        filtered = checkpoint.copy()
        values = checkpoint["channel_values"].copy()
        for channel in _TRANSIENT_CHANNELS:
            if channel in values:
                values[channel] = None
        filtered["channel_values"] = values
        return await super().aput(config, filtered, metadata, new_versions)

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        filtered = [(channel, value) for channel, value in writes if channel not in _TRANSIENT_CHANNELS]
        await super().aput_writes(config, filtered, task_id, task_path)


@lru_cache
def get_checkpoint_engine() -> AsyncEngine:
    settings = get_settings()
    return create_async_engine(
        make_url(settings.database_url).set(drivername="postgresql+psycopg"),
        pool_size=settings.database_pool_size, max_overflow=settings.database_max_overflow,
        pool_pre_ping=True,
    )


async def transactional_saver(connection: AsyncConnection) -> PrivacyFilteredPostgresSaver:
    # All statements use the same physical connection and outer transaction as messages.
    await connection.exec_driver_sql("SET LOCAL search_path TO mentoros_checkpoints, public")
    raw = await connection.get_raw_connection()
    saver = PrivacyFilteredPostgresSaver(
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
