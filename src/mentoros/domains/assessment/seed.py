"""Idempotent authored exercise installation; never overwrite an existing answer key."""

from uuid import NAMESPACE_URL, uuid5

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.domains.assessment.data.error_patterns import PATTERN_EXERCISES
from mentoros.domains.assessment.data.mathematics import EXERCISES
from mentoros.domains.assessment.models import Exercise
from mentoros.domains.curriculum.misconception_seed import ensure_misconception
from mentoros.domains.curriculum.service import CurriculumReader


async def seed_mathematics_exercises(session: AsyncSession) -> int:
    curriculum = CurriculumReader(session)
    subject_id = await curriculum.subject_id("math")
    for spec in EXERCISES:
        topic = await curriculum.topic(subject_id, spec.topic_code)
        identity = uuid5(NAMESPACE_URL, f"https://mentoros.local/exercises/math/{spec.topic_code}/day6-v1")
        await session.execute(insert(Exercise).values(
            id=identity, topic_id=topic.id, question_text=spec.question,
            answer_expression=spec.expected, difficulty=spec.difficulty,
            params={"answer_variable": "x"},
        ).on_conflict_do_nothing(index_elements=["id"]))
    return len(EXERCISES)


async def seed_error_pattern_exercises(session: AsyncSession) -> int:
    curriculum = CurriculumReader(session)
    subject_id = await curriculum.subject_id("math")
    for spec in PATTERN_EXERCISES:
        topic = await curriculum.topic(subject_id, spec.topic_code)
        await ensure_misconception(session, topic.id, spec.misconception_code, spec.description)
        identity = uuid5(NAMESPACE_URL, f"https://mentoros.local/exercises/math/day8/{spec.slug}/v1")
        await session.execute(insert(Exercise).values(
            id=identity, topic_id=topic.id, question_text=spec.question,
            answer_expression=spec.expected, difficulty=spec.difficulty,
            params={"answer_variable": "x", "error_patterns": [
                {"code": spec.misconception_code, "expression": spec.wrong_expression},
            ]},
        ).on_conflict_do_nothing(index_elements=["id"]))
    return len(PATTERN_EXERCISES)
