"""Explicit synthetic fixtures for tests and demo, never enabled by production config."""

from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from mentoros_ai.assessment.authored_patterns import PATTERN_EXERCISES
from mentoros_ai.assessment.schemas import AnswerRules, ErrorPattern
from mentoros_ai.contracts.adaptive import AdaptiveRequest, AnswerLearningInput
from mentoros_ai.contracts.assessment import AssessmentRequest
from mentoros_ai.contracts.context import (
    LearningContext,
    MasteryEvidence,
    PrerequisiteContext,
    RecentMessage,
)
from mentoros_ai.contracts.exercises import ExerciseQuestion
from mentoros_ai.contracts.tutoring import TutoringRequest

DEMO_TOKEN = "synthetic-demo-only-do-not-use-in-production"
DEMO_TIME = datetime(2026, 11, 30, 12, tzinfo=UTC)


def synthetic_id(name: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"https://synthetic.mentoros.invalid/{name}")


def synthetic_context(student: str = "student-a", session: str = "session-a") -> LearningContext:
    return LearningContext(
        student_id=synthetic_id(student), session_id=synthetic_id(session),
        subject_code="math", topic_id=synthetic_id("fractions"), topic_code="fractions",
        snapshot_version="synthetic-v1", mastery=MasteryEvidence(score=0.25, attempts_count=4),
        prerequisites=(PrerequisiteContext(
            topic_code="arithmetic", mastery=MasteryEvidence(score=0.7, attempts_count=8),
        ),), recent_messages=(RecentMessage(role="student", content="Help me add fractions."),),
    )


def synthetic_turn(context: LearningContext | None = None, *, inline: bool = False) -> TutoringRequest:
    context = context or synthetic_context()
    return TutoringRequest(
        student_id=context.student_id, session_id=context.session_id,
        subject_code=context.subject_code, topic_code=context.topic_code,
        snapshot_version=context.snapshot_version, request_id=synthetic_id("turn"),
        student_message="Help me understand fractions.",
        active_exercise_id=context.active_exercise_id, context=context if inline else None,
    )


def synthetic_assessment(index: int = 0) -> AssessmentRequest:
    context = synthetic_context()
    item = PATTERN_EXERCISES[index]
    return AssessmentRequest(
        request_id=synthetic_id(f"evaluate-{index}"), snapshot_version=context.snapshot_version,
        student_id=context.student_id, session_id=context.session_id,
        subject_code=context.subject_code, topic_id=synthetic_id(item.topic_code),
        topic_code=item.topic_code, exercise_id=synthetic_id(item.slug),
        assignment_id=synthetic_id(f"assignment-{index}"), attempt_id=synthetic_id(f"attempt-{index}"),
        submission_id=synthetic_id(f"submission-{index}"), answer=item.wrong_expression,
        reference_expression=item.expected, rules=AnswerRules(error_patterns=(ErrorPattern(
            code=item.misconception_code, expression=item.wrong_expression,
        ),)),
    )


def synthetic_question(index: int, label: str) -> ExerciseQuestion:
    assessment = synthetic_assessment(index)
    return ExerciseQuestion(
        exercise_id=assessment.exercise_id, assignment_id=synthetic_id(f"assignment-{label}"),
        topic_id=assessment.topic_id, topic_code=assessment.topic_code,
        question_text=PATTERN_EXERCISES[index].question,
        difficulty=PATTERN_EXERCISES[index].difficulty,
        safe_hints=("Find a common denominator before combining the fractions.",),
    )


def synthetic_answer(
    context: LearningContext, index: int, label: str, *, correct: bool = False,
    answer: str | None = None, hints_used: int = 0,
) -> AdaptiveRequest:
    question = context.active_exercise
    if question is None:
        raise ValueError("Synthetic answer needs an explicitly presented authored exercise")
    base = synthetic_assessment(index)
    assessment = base.model_copy(update={
        "student_id": context.student_id, "session_id": context.session_id,
        "snapshot_version": context.snapshot_version,
        "request_id": synthetic_id(f"request-{label}"),
        "attempt_id": synthetic_id(f"attempt-{label}"),
        "assignment_id": question.assignment_id, "submission_id": synthetic_id(f"submission-{label}"),
        "answer": answer if answer is not None else base.reference_expression if correct else base.answer,
    })
    return AdaptiveRequest(
        **{**synthetic_turn(context, inline=True).model_dump(),
           "request_id": assessment.request_id, "student_message": assessment.answer, "intent": "answer",
           "assessment_input": assessment},
        answer_learning=AnswerLearningInput(
            attempted_at=DEMO_TIME + timedelta(minutes={"wrong-a": 1, "wrong-b": 2, "correct": 3}.get(label, 0)),
            hints_used=hints_used,
        ),
    )
