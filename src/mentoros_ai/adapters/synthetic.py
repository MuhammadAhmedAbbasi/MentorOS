"""Explicit synthetic fixtures for tests and demo, never enabled by production config."""

from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from mentoros_ai.assessment.authored_patterns import PATTERN_EXERCISES
from mentoros_ai.assessment.schemas import AnswerRules, ErrorPattern
from mentoros_ai.contracts.assessment import AssessmentRequest
from mentoros_ai.contracts.context import (
    LearningContext,
    MasteryEvidence,
    PrerequisiteContext,
    RecentMessage,
)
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
