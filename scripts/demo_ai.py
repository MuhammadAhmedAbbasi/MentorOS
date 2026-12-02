"""Run real internal API operations with explicitly non-durable synthetic learning state."""

import asyncio
import json
import os
from decimal import Decimal

import httpx
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from pydantic import SecretStr

from mentoros_ai.adapters.mock_backend import InMemoryContextLoader
from mentoros_ai.adapters.synthetic import (
    DEMO_TIME,
    DEMO_TOKEN,
    synthetic_assessment,
    synthetic_context,
    synthetic_id,
    synthetic_turn,
)
from mentoros_ai.contracts.assessment import AssessmentResponse
from mentoros_ai.contracts.mastery import MasteryRequest
from mentoros_ai.contracts.misconceptions import (
    EvaluatedAttempt,
    MisconceptionRequest,
    MisconceptionResponse,
)
from mentoros_ai.core.config import Settings
from mentoros_ai.main import create_app
from mentoros_ai.teaching.generation import TeachingGenerator


async def demonstrate() -> dict:
    context = synthetic_context()
    loader = InMemoryContextLoader([context])
    settings = Settings(service_token=SecretStr(os.getenv("SERVICE_TOKEN") or DEMO_TOKEN))
    app = create_app(
        settings, loader=loader,
        generator=TeachingGenerator(FakeListChatModel(responses=[
            ("A fraction names equal-sized parts. To add unlike fractions, use equivalent "
            "fractions with the same denominator, then combine the numerators."),
        ]), settings=settings, model_name="synthetic-fake"),
    )
    actions = []
    confidence = []
    score = "0.250"
    attempts = 4
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://synthetic.invalid",
        headers={"Authorization": f"Bearer {settings.service_token.get_secret_value()}"},
    ) as client:
        assert (await client.get("/health")).status_code == 200

        async def decide() -> str:
            response = await client.post("/internal/v1/tutoring/decide",
                                         json=synthetic_turn().model_dump(mode="json"))
            response.raise_for_status()
            return response.json()["decision"]["action"]

        actions.append(await decide())
        generated = await client.post(
            "/internal/v1/tutoring/generate", json=synthetic_turn().model_dump(mode="json"),
        )
        generated.raise_for_status()
        teaching = generated.json()["teaching_response"]
        for index in (0, 1):
            exercise = synthetic_assessment(index)
            response = await client.post("/internal/v1/assessment/evaluate",
                                         json=exercise.model_dump(mode="json"))
            response.raise_for_status()
            evaluated = AssessmentResponse.model_validate_json(response.content)
            mastery = MasteryRequest(
                student_id=context.student_id, session_id=context.session_id,
                subject_code=context.subject_code, topic_id=exercise.topic_id,
                topic_code=exercise.topic_code, snapshot_version=context.snapshot_version,
                request_id=synthetic_id(f"mastery-{index}"), attempt_id=exercise.attempt_id,
                previous_score=Decimal(score), attempts_count=attempts,
                result=evaluated.public_result.result, difficulty=3 + index,
                hints_used=0, attempted_at=DEMO_TIME,
            )
            response = await client.post("/internal/v1/mastery/calculate",
                                         json=mastery.model_dump(mode="json"))
            response.raise_for_status()
            score = response.json()["calculation"]["new_score"]
            attempts = response.json()["attempts_count_after"]
            memory = MisconceptionRequest(
                student_id=context.student_id, session_id=context.session_id,
                subject_code=context.subject_code, topic_id=exercise.topic_id,
                topic_code=exercise.topic_code, snapshot_version=context.snapshot_version,
                request_id=synthetic_id(f"memory-{index}"),
                current_attempt=EvaluatedAttempt(
                    attempt_id=exercise.attempt_id, exercise_id=exercise.exercise_id,
                    attempted_at=DEMO_TIME, evaluation=evaluated.internal_evaluation,
                ),
            )
            # Only the explicit demo adapter consumes proposals into synthetic memory.
            observed = await loader.simulate_observation(memory)
            confidence.append(str(observed.hypotheses[0].confidence))
            actions.append(await decide())
        # Exercise the pure HTTP analysis endpoint using the same verified synthetic ledger.
        groups = (await loader.load(synthetic_turn_scope())).misconceptions
        analysis = memory.model_copy(update={
            "current_attempt": None,
            "verified_observations": tuple(item for group in groups for item in group.observations),
        })
        response = await client.post("/internal/v1/misconceptions/analyze",
                                     json=analysis.model_dump(mode="json"))
        response.raise_for_status()
        assert MisconceptionResponse.model_validate_json(response.content).hypotheses[0].confirmed
    assert actions == ["explain", "explain", "worked_example"]
    assert confidence == ["0.400", "0.600"]
    return {
        "mode": "development-only, synthetic, non-durable", "actions": actions,
        "confidence": confidence, "proposed_score": score, "persistence": "not_committed",
        "sample_teaching": teaching,
    }


def synthetic_turn_scope():
    from mentoros_ai.contracts.context import ContextRequest

    turn = synthetic_turn()
    return ContextRequest(**turn.model_dump(include={
        "student_id", "session_id", "subject_code", "topic_code", "snapshot_version",
    }))


if __name__ == "__main__":
    print(json.dumps(asyncio.run(demonstrate()), indent=2))
