"""Five-turn synthetic learning scenario. Explicit mock consumption, never DB storage."""

import argparse
import asyncio
import json
from decimal import Decimal

import httpx
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from pydantic import SecretStr

from mentoros_ai.adapters.synthetic import (
    DEMO_TOKEN,
    synthetic_answer,
    synthetic_context,
    synthetic_id,
    synthetic_question,
    synthetic_turn,
)
from mentoros_ai.adapters.synthetic_learning import SyntheticLearningScenario
from mentoros_ai.contracts.adaptive import (
    AdaptiveLearningResult,
    AdaptiveRequest,
)
from mentoros_ai.core.config import Settings
from mentoros_ai.main import create_app
from mentoros_ai.teaching.generation import TeachingGenerator


async def demonstrate(*, live: bool = False) -> dict:
    settings = Settings(service_token=SecretStr(DEMO_TOKEN))
    fixture = synthetic_context().model_copy(update={"snapshot_version": "synthetic-adaptive-0"})
    scenario = SyntheticLearningScenario([fixture])
    generator = None if live else TeachingGenerator(
        FakeListChatModel(responses=[
            "Fractions count equal-sized parts. To add them, first use a common denominator.",
            ("Use equivalent fractions with equal-sized parts. Keep the common denominator "
             "when combining the numerators; adding the denominators would change the part size."),
        ]), settings=settings, model_name="synthetic-fake",
    )
    app = create_app(settings, loader=scenario.loader, generator=generator)
    transcript = []
    context = fixture
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://synthetic.invalid",
        headers={"Authorization": f"Bearer {DEMO_TOKEN}"},
    ) as client:
        async def turn(request: AdaptiveRequest) -> AdaptiveLearningResult:
            nonlocal context
            response = await client.post("/internal/v1/tutoring/adapt", json=request.model_dump(mode="json"))
            response.raise_for_status()
            result = AdaptiveLearningResult.model_validate_json(response.content)
            context = await scenario.apply_turn(request, result)
            transcript.append({
                "input_snapshot": result.snapshot_version, "simulated_snapshot_after": context.snapshot_version,
                "decision": result.decision.action, "assessment": result.assessment.public_result.result if result.assessment else None,
                "teaching": result.teaching_response.model_dump(mode="json") if result.teaching_response else None,
                "proposed_score": str(result.mastery_proposal.calculation.new_score) if result.mastery_proposal else None,
                "hypotheses": [item.model_dump(mode="json") for item in result.misconception_analysis.hypotheses]
                if result.misconception_analysis else [],
                "next_action": result.next_action.model_dump(mode="json"), "persistence": result.persistence,
            })
            return result

        initial = await turn(AdaptiveRequest(**{
            **synthetic_turn(context, inline=True).model_dump(), "request_id": synthetic_id("explain-turn"),
        }))
        assert initial.decision.action == "explain"
        context = scenario.present_exercise(context, synthetic_question(0, "wrong-a"))
        first = await turn(synthetic_answer(context, 0, "wrong-a"))
        assert first.misconception_analysis is not None
        assert first.misconception_analysis.hypotheses[0].confidence == Decimal("0.400")
        context = scenario.present_exercise(context, synthetic_question(1, "wrong-b"))
        second = await turn(synthetic_answer(context, 1, "wrong-b"))
        assert second.misconception_analysis is not None
        assert second.misconception_analysis.hypotheses[0].confirmed
        worked = await turn(AdaptiveRequest(**{
            **synthetic_turn(context, inline=True).model_dump(), "request_id": synthetic_id("worked-turn"),
        }))
        assert worked.decision.action == "worked_example"
        context = scenario.present_exercise(context, synthetic_question(0, "correct"))
        correct = await turn(synthetic_answer(context, 0, "correct", correct=True))
        assert correct.assessment is not None and correct.mastery_proposal is not None
        assert correct.misconception_analysis is not None
        assert correct.assessment.public_result.result == "correct"
        assert correct.mastery_proposal.calculation.new_score == Decimal("0.240")
        assert correct.misconception_analysis.hypotheses[0].confirmed
    assert context.mastery is not None
    return {
        "mode": "development-only, synthetic, non-durable", "model_mode": "live Ollama" if live else "fake",
        "turns": transcript, "final_simulated_score": context.mastery.score,
        "note": "Python calculated proposals; apply_turn explicitly simulated backend consumption. Restart loses this state.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use configured Ollama; no model download or substitution")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(demonstrate(live=args.live)), indent=2))
