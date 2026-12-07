"""Export reviewed OpenAPI and synthetic Java request/response examples."""

import asyncio
import json
from decimal import Decimal
from pathlib import Path

from langchain_core.language_models.fake_chat_models import FakeListChatModel

from mentoros_ai.adapters.mock_backend import InMemoryContextLoader
from mentoros_ai.adapters.synthetic import (
    DEMO_TIME,
    synthetic_answer,
    synthetic_assessment,
    synthetic_context,
    synthetic_id,
    synthetic_question,
    synthetic_turn,
)
from mentoros_ai.agent.service import TutoringAgentService
from mentoros_ai.assessment.evaluator import MathEvaluator
from mentoros_ai.assessment.service import evaluate_assessment
from mentoros_ai.contracts.adaptive import AdaptiveRequest
from mentoros_ai.contracts.context import LearningContext
from mentoros_ai.contracts.mastery import MasteryRequest
from mentoros_ai.contracts.misconceptions import EvaluatedAttempt, MisconceptionRequest
from mentoros_ai.core.config import Settings
from mentoros_ai.main import app
from mentoros_ai.mastery.service import propose_mastery
from mentoros_ai.misconceptions.evidence import analyze_misconceptions
from mentoros_ai.teaching.generation import TeachingGenerator


async def export() -> None:
    docs = Path(__file__).resolve().parents[1] / "docs"
    examples = docs / "examples"
    examples.mkdir(parents=True, exist_ok=True)

    def write(name, value):
        (docs / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    write("openapi.json", app.openapi())
    context = synthetic_context()
    write("examples/learning-context.json", context.model_dump(mode="json"))
    write("examples/context-request.json", synthetic_turn().model_dump(mode="json", include={
        "student_id", "session_id", "subject_code", "topic_code", "snapshot_version",
        "active_exercise_id",
    }))
    write("examples/tutoring-request.json", synthetic_turn(inline=True).model_dump(mode="json"))

    tutoring = await TutoringAgentService(InMemoryContextLoader([context]), MathEvaluator()).decide(
        synthetic_turn(),
    )
    write("examples/tutoring-response.json", tutoring.model_dump(mode="json"))
    generation_request = synthetic_turn(inline=True)
    generator = TeachingGenerator(
        FakeListChatModel(responses=[
            ("A fraction names equal-sized parts of a whole. The denominator tells how many "
            "equal parts make the whole, and the numerator tells how many parts we mean."),
        ]),
        model_name="qwen2.5:3b",
    )
    generated = await TutoringAgentService(
        InMemoryContextLoader([context]), MathEvaluator(), generator=generator,
    ).generate(generation_request)
    write("examples/tutoring-generation-request.json", generation_request.model_dump(mode="json"))
    write("examples/tutoring-generation-response.json", generated.model_dump(mode="json"))
    for mode in ("authored", "disabled"):
        controlled = await TutoringAgentService(
            InMemoryContextLoader([context]), MathEvaluator(),
            settings=Settings.model_validate({"app_env": "test", "teaching_mode": mode}),
        ).generate(generation_request)
        write(f"examples/tutoring-{mode}-response.json", controlled.model_dump(mode="json"))
    evaluator = MathEvaluator()
    existing: tuple = ()
    for index in (0, 1):
        assessment = synthetic_assessment(index)
        result = await evaluate_assessment(assessment, evaluator)
        if index == 0:
            write("examples/assessment-request.json", assessment.model_dump(mode="json"))
            write("examples/assessment-response.json", result.model_dump(mode="json"))
        analysis = MisconceptionRequest(
            student_id=context.student_id, session_id=context.session_id,
            subject_code=context.subject_code, topic_id=assessment.topic_id,
            topic_code=assessment.topic_code, request_id=synthetic_id(f"analyze-{index}"),
            snapshot_version=context.snapshot_version, verified_observations=existing,
            current_attempt=EvaluatedAttempt(
                attempt_id=assessment.attempt_id, exercise_id=assessment.exercise_id,
                attempted_at=DEMO_TIME, evaluation=result.internal_evaluation,
            ),
        )
        proposed = analyze_misconceptions(analysis)
        existing = (*existing, *proposed.candidate_observations)
        write(f"examples/misconceptions-{index + 1}-request.json", analysis.model_dump(mode="json"))
        write(f"examples/misconceptions-{index + 1}-response.json", proposed.model_dump(mode="json"))
    mastery = MasteryRequest(
        student_id=context.student_id, session_id=context.session_id, subject_code=context.subject_code,
        topic_id=synthetic_id("fractions"), topic_code="fractions", snapshot_version="synthetic-v1",
        request_id=synthetic_id("calculate"), attempt_id=synthetic_id("attempt-0"),
        previous_score=Decimal("0.250"), attempts_count=4, result="incorrect", difficulty=3,
        hints_used=0, attempted_at=DEMO_TIME,
    )
    write("examples/mastery-request.json", mastery.model_dump(mode="json"))
    write("examples/mastery-response.json", propose_mastery(mastery).model_dump(mode="json"))
    question = synthetic_question(0, "wrong-a")
    active = LearningContext.model_validate({
        **context.model_dump(), "active_exercise": question, "active_exercise_id": question.exercise_id,
    })
    adaptive_service = TutoringAgentService(
        InMemoryContextLoader([active]), evaluator,
        generator=TeachingGenerator(
            FakeListChatModel(responses=[question.safe_hints[0]]), model_name="synthetic-fake",
        ),
    )
    adaptive_request = synthetic_answer(active, 0, "wrong-a")
    adaptive_result = await adaptive_service.adapt(adaptive_request)
    write("examples/adaptive-answer-request.json", adaptive_request.model_dump(mode="json"))
    write("examples/adaptive-answer-response.json", adaptive_result.model_dump(mode="json"))
    hint_request = AdaptiveRequest(**{
        **synthetic_turn(active, inline=True).model_dump(), "requested_action": "hint",
    })
    hint_result = await adaptive_service.adapt(hint_request)
    write("examples/adaptive-hint-request.json", hint_request.model_dump(mode="json"))
    write("examples/adaptive-hint-response.json", hint_result.model_dump(mode="json"))


if __name__ == "__main__":
    asyncio.run(export())
