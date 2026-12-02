"""AI orchestration: fresh graph, transient trusted key, structured proposals only."""

from mentoros_ai.agent.graph import build_tutoring_graph
from mentoros_ai.agent.state import TutoringState
from mentoros_ai.assessment.schemas import AssessmentRecord, Evaluator
from mentoros_ai.assessment.service import evaluate_assessment
from mentoros_ai.contracts.assessment import AssessmentResponse
from mentoros_ai.contracts.context import ContextLoader, ContextRequest, validate_scope
from mentoros_ai.contracts.tutoring import (
    TeachingContent,
    TutoringGenerationResponse,
    TutoringRequest,
    TutoringResponse,
)
from mentoros_ai.core.config import Settings, get_settings
from mentoros_ai.core.exceptions import ContextMismatchError, MentorOSError
from mentoros_ai.llm.provider import get_chat_model
from mentoros_ai.teaching.generation import TeachingGenerator, fallback_content, teaching_kind


class TutoringAgentService:
    def __init__(
        self, loader: ContextLoader, evaluator: Evaluator, *,
        generator: TeachingGenerator | None = None, settings: Settings | None = None,
    ):
        self.loader = loader
        self.evaluator = evaluator
        self.generator = generator
        self.settings = settings or get_settings()

    async def decide(self, request: TutoringRequest) -> TutoringResponse:
        result, context, assessment, _generated = await self._execute(request, generate=False)
        return TutoringResponse(
            student_id=request.student_id, session_id=request.session_id,
            subject_code=request.subject_code, request_id=request.request_id,
            snapshot_version=context.snapshot_version, route=result.route,
            diagnostic_signal=result.diagnostic_signal, decision=result.decision,
            topic_code=context.topic_code, assessment=assessment,
            event_proposals=assessment.event_proposals if assessment else (),
        )

    async def generate(self, request: TutoringRequest) -> TutoringGenerationResponse:
        result, context, assessment, generated = await self._execute(request, generate=True)
        if generated is None:
            raise MentorOSError("Graph returned no teaching content")
        return TutoringGenerationResponse(
            student_id=request.student_id, session_id=request.session_id,
            subject_code=request.subject_code, request_id=request.request_id,
            snapshot_version=context.snapshot_version, route=result.route,
            diagnostic_signal=result.diagnostic_signal, decision=result.decision,
            topic_code=context.topic_code, assessment=assessment,
            event_proposals=assessment.event_proposals if assessment else (),
            teaching_response=generated,
        )

    async def _execute(self, request: TutoringRequest, *, generate: bool):
        scope = ContextRequest(
            student_id=request.student_id, session_id=request.session_id,
            subject_code=request.subject_code, topic_code=request.topic_code,
            active_exercise_id=request.active_exercise_id, snapshot_version=request.snapshot_version,
        )
        context = validate_scope(
            request.context if request.context is not None else await self.loader.load(scope), scope,
        )
        if request.assessment_input and context.topic_id != request.assessment_input.topic_id:
            raise ContextMismatchError("Assessment topic identity differs from authorized context")
        # A supplied authorized snapshot is read through the same protocol. It is
        # request-local; this does not enable the development mock persistence mode.
        class SnapshotLoader:
            async def load(self, query: ContextRequest):
                return validate_scope(context, query)

        assessment: AssessmentResponse | None = None

        async def evaluate(_state: TutoringState) -> AssessmentRecord:
            nonlocal assessment
            if request.assessment_input is None:
                raise MentorOSError("Missing trusted assessment input")
            # The reference key is captured here and never enters graph state.
            assessment = await evaluate_assessment(request.assessment_input, self.evaluator)
            return assessment.public_result

        async def teach(state: TutoringState) -> TeachingContent:
            if self.generator is None:
                try:
                    generator = TeachingGenerator(get_chat_model(self.settings), settings=self.settings)
                except ValueError:
                    return fallback_content(
                        "provider_unavailable", context.topic_code, self.settings.llm_model,
                        teaching_kind(state.decision.action if state.decision else None),
                    )
            else:
                generator = self.generator
            try:
                return await generator.generate(state)
            except ValueError:
                return generator.unavailable(state)

        graph = build_tutoring_graph(
            SnapshotLoader(), answer_handler=evaluate if request.assessment_input else None,
            generation_handler=teach if generate else None,
        )
        state = TutoringState(
            student_id=request.student_id, session_id=request.session_id,
            subject_code=request.subject_code, student_message=request.student_message,
            intent=request.intent, requested_action=request.requested_action,
            current_topic_code=context.topic_code, active_exercise_id=context.active_exercise_id,
            snapshot_version=context.snapshot_version,
        )
        result = TutoringState.model_validate(await graph.ainvoke(state.model_dump()))
        if result.route is None or result.decision is None:
            raise MentorOSError("Graph returned no decision")
        generated = result.teaching_response
        if generate and generated is None:
            generated = fallback_content(
                "unsupported_action", context.topic_code, self.settings.llm_model,
                unavailable=True,
            )
            result = result.model_copy(update={"teaching_response": generated})
        return result, context, assessment, generated
