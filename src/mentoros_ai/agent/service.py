"""AI orchestration: fresh graph, transient trusted key, structured proposals only."""

from decimal import Decimal

from mentoros_ai.agent.graph import build_tutoring_graph
from mentoros_ai.agent.state import TutoringState
from mentoros_ai.assessment.schemas import AssessmentRecord, Evaluator
from mentoros_ai.assessment.service import evaluate_assessment
from mentoros_ai.contracts.adaptive import AdaptiveLearningResult, AdaptiveRequest
from mentoros_ai.contracts.assessment import AssessmentResponse
from mentoros_ai.contracts.context import ContextLoader, ContextRequest, validate_scope
from mentoros_ai.contracts.mastery import MasteryRequest
from mentoros_ai.contracts.misconceptions import EvaluatedAttempt, MisconceptionRequest
from mentoros_ai.contracts.tutoring import (
    TeachingContent,
    TutoringGenerationResponse,
    TutoringRequest,
    TutoringResponse,
)
from mentoros_ai.core.config import Settings, get_settings, reject_content_tracing
from mentoros_ai.core.exceptions import (
    AttemptAlreadyObservedError,
    ContextMismatchError,
    MentorOSError,
)
from mentoros_ai.llm.provider import get_chat_model
from mentoros_ai.mastery.service import propose_mastery
from mentoros_ai.misconceptions.evidence import analyze_misconceptions
from mentoros_ai.teaching.authored import authored_content
from mentoros_ai.teaching.generation import TeachingGenerator, fallback_content, teaching_kind
from mentoros_ai.teaching.planner import plan_next_action


class TutoringAgentService:
    def __init__(
        self, loader: ContextLoader, evaluator: Evaluator, *,
        generator: TeachingGenerator | None = None, settings: Settings | None = None,
    ):
        self.loader = loader
        self.evaluator = evaluator
        self.generator = generator
        self.settings = Settings.model_validate((settings or get_settings()).model_dump())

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

    async def adapt(self, request: AdaptiveRequest) -> AdaptiveLearningResult:
        """Execute one graph turn, calculate pure learning proposals, then plan.

        No synthetic update happens here. Even a confirmed proposal must be verified
        and committed by the backend before it appears in a subsequent context.
        """
        request = AdaptiveRequest.model_validate(request.model_dump())
        context = await self._context_for(request)
        assessment_input = request.assessment_input
        if assessment_input is not None:
            question = context.active_exercise
            if question is None:
                raise ValueError("Adaptive assessment requires authorized question metadata")
            if (question.exercise_id, question.assignment_id, question.topic_id, question.topic_code) != (
                assessment_input.exercise_id, assessment_input.assignment_id,
                assessment_input.topic_id, assessment_input.topic_code,
            ):
                raise ContextMismatchError("Assessment and question do not share the authorized scope")
            # heuristic-v1 uses .001 scores. Do not round a caller's finer snapshot
            # into a different authoritative score before calculating.
            score = Decimal(str(context.mastery.score)) if context.mastery else Decimal("0.000")
            if score != score.quantize(Decimal("0.001")):
                raise ValueError("Adaptive mastery snapshots require thousandth precision")
            if context.mastery and context.mastery.attempts_count == 0 and (
                score != 0 or context.mastery.last_attempt_at is not None
            ):
                raise ValueError("An unknown mastery snapshot cannot assert scored evidence")
            if any(item.attempt_id == assessment_input.attempt_id
                   for group in context.misconceptions for item in group.observations):
                # A ledger can reveal a known replay, but cannot reconstruct its
                # original mastery audit. Java must return that committed result.
                raise AttemptAlreadyObservedError("Attempt is already present in the observation ledger")
        turn = TutoringRequest.model_validate({
            **request.model_dump(include=set(TutoringRequest.model_fields)), "context": context,
        })
        state, context, assessment, teaching = await self._execute(
            turn, generate=request.generate_teaching and assessment_input is None,
        )
        mastery = None
        misconceptions = None
        proposals = assessment.event_proposals if assessment else ()
        if assessment is not None:
            if assessment_input is None or request.answer_learning is None or context.active_exercise is None:
                raise MentorOSError("Adaptive evaluation requires complete learning evidence")
            metadata = request.answer_learning
            scope = assessment_input.model_dump(include={
                "request_id", "snapshot_version", "student_id", "session_id", "subject_code",
                "topic_id", "topic_code", "attempt_id",
            })
            mastery = propose_mastery(MasteryRequest(
                **scope, previous_score=Decimal(str(context.mastery.score)) if context.mastery else Decimal(0),
                attempts_count=context.mastery.attempts_count if context.mastery else 0,
                previous_attempt_at=context.mastery.last_attempt_at if context.mastery else None,
                attempted_at=metadata.attempted_at, hints_used=metadata.hints_used,
                difficulty=context.active_exercise.difficulty, result=assessment.public_result.result,
            ))
            misconceptions = analyze_misconceptions(MisconceptionRequest(
                **{key: value for key, value in scope.items() if key != "attempt_id"},
                verified_observations=tuple(
                    item for group in context.misconceptions for item in group.observations
                ),
                current_attempt=EvaluatedAttempt(
                    attempt_id=assessment_input.attempt_id, exercise_id=assessment_input.exercise_id,
                    attempted_at=metadata.attempted_at, evaluation=assessment.internal_evaluation,
                ),
            ))
            proposals = (*proposals, *mastery.event_proposals, *misconceptions.event_proposals)
        if state.decision is None or state.route is None:
            raise MentorOSError("Adaptive graph returned no decision")
        return AdaptiveLearningResult(
            student_id=request.student_id, session_id=request.session_id, subject_code=request.subject_code,
            request_id=request.request_id, snapshot_version=context.snapshot_version,
            route=state.route, decision=state.decision, diagnostic_signal=state.diagnostic_signal,
            topic_code=context.topic_code, assessment=assessment, teaching_response=teaching,
            mastery_proposal=mastery, misconception_analysis=misconceptions,
            event_proposals=proposals,
            next_action=plan_next_action(
                context, state.decision, evaluation=assessment.internal_evaluation if assessment else None,
                mastery=mastery, misconceptions=misconceptions, requested_action=request.requested_action,
            ),
        )

    async def _context_for(self, request: TutoringRequest):
        scope = ContextRequest(
            student_id=request.student_id, session_id=request.session_id,
            subject_code=request.subject_code, topic_code=request.topic_code,
            active_exercise_id=request.active_exercise_id, snapshot_version=request.snapshot_version,
        )
        return validate_scope(
            request.context if request.context is not None else await self.loader.load(scope), scope,
        )

    async def _execute(self, request: TutoringRequest, *, generate: bool):
        reject_content_tracing()
        context = await self._context_for(request)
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
            if self.settings.teaching_mode == "disabled":
                return fallback_content(
                    "generation_disabled", context.topic_code, "disabled",
                    teaching_kind(state.decision.action if state.decision else None), unavailable=True,
                )
            if self.settings.teaching_mode == "authored":
                return authored_content(state)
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
