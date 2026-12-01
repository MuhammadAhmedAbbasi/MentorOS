"""Exercise assignment and attempt ownership; reference material stays inside assessment."""

from datetime import UTC, datetime
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from mentoros.core.exceptions import AssessmentError
from mentoros.domains.assessment.models import Exercise, ExerciseAssignment, ExerciseAttempt
from mentoros.domains.assessment.schemas import (
    AnswerRules,
    AnswerSubmission,
    AssessmentRecord,
    AssignedExercise,
    Evaluation,
    Evaluator,
)
from mentoros.domains.curriculum.service import CurriculumReader, TopicReference


class AssignmentService:
    """Caller must hold the owned session row lock throughout mutation methods."""

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _rules(exercise: Exercise) -> AnswerRules:
        try:
            return AnswerRules.model_validate(exercise.params)
        except ValidationError:
            raise AssessmentError("Exercise answer configuration is unsupported") from None

    async def active(self, student_id: UUID, session_id: UUID) -> ExerciseAssignment | None:
        return await self.session.scalar(select(ExerciseAssignment).where(
            ExerciseAssignment.student_id == student_id, ExerciseAssignment.session_id == session_id,
            ExerciseAssignment.completed_at.is_(None),
        ))

    async def owned(self, student_id: UUID, session_id: UUID, assignment_id: UUID) -> ExerciseAssignment:
        assignment = await self.session.scalar(select(ExerciseAssignment).where(
            ExerciseAssignment.student_id == student_id, ExerciseAssignment.session_id == session_id,
            ExerciseAssignment.id == assignment_id,
        ))
        if assignment is None:
            raise AssessmentError("Exercise assignment not found")
        return assignment

    async def _exercise(self, assignment: ExerciseAssignment) -> Exercise:
        exercise = await self.session.get(Exercise, assignment.exercise_id)
        if exercise is None:
            raise AssessmentError("Assigned exercise not found")
        return exercise

    async def topic(self, assignment: ExerciseAssignment, subject_id: UUID) -> TopicReference:
        exercise = await self._exercise(assignment)
        return await CurriculumReader(self.session).topic_by_id(subject_id, exercise.topic_id)

    async def validate_active(
        self, student_id: UUID, session_id: UUID, subject_id: UUID, exercise_id: UUID,
    ) -> TopicReference:
        assignment = await self.active(student_id, session_id)
        if assignment is None or assignment.exercise_id != exercise_id:
            raise AssessmentError("Active exercise assignment not found")
        return await self.topic(assignment, subject_id)

    async def assign(
        self, student_id: UUID, session_id: UUID, subject_id: UUID, topic_code: str, difficulty: int,
    ) -> tuple[AssignedExercise, bool]:
        topic = await CurriculumReader(self.session).topic(subject_id, topic_code)
        active = await self.active(student_id, session_id)
        if active is not None:
            active_topic = await self.topic(active, subject_id)
            if active_topic.id != topic.id:
                raise AssessmentError("Complete the current exercise before assigning another topic")
            return await self.public(active, subject_id), False
        # Choose an authored exercise deterministically; do not generate an answer key with an LLM.
        seen = select(ExerciseAssignment.id).where(
            ExerciseAssignment.student_id == student_id, ExerciseAssignment.exercise_id == Exercise.id,
        ).exists()
        exercise = await self.session.scalar(select(Exercise).where(Exercise.topic_id == topic.id)
            .order_by(seen, func.abs(Exercise.difficulty - difficulty), Exercise.id).limit(1))
        if exercise is None:
            raise AssessmentError("No exercise is available for this topic")
        self._rules(exercise)
        assignment = ExerciseAssignment(
            student_id=student_id, session_id=session_id, exercise_id=exercise.id,
        )
        self.session.add(assignment)
        await self.session.flush()
        return await self.public(assignment, subject_id), True

    async def public(self, assignment: ExerciseAssignment, subject_id: UUID) -> AssignedExercise:
        exercise = await self._exercise(assignment)
        topic = await self.topic(assignment, subject_id)
        return AssignedExercise(
            assignment_id=assignment.id, exercise_id=exercise.id, topic_code=topic.code,
            question_text=exercise.question_text, difficulty=exercise.difficulty,
        )

    async def replay(
        self, student_id: UUID, session_id: UUID, submission: AnswerSubmission,
    ) -> AssessmentRecord | None:
        attempt = await self.session.scalar(select(ExerciseAttempt).where(
            ExerciseAttempt.student_id == student_id,
            ExerciseAttempt.submission_id == submission.submission_id,
        ))
        if attempt is None:
            return None
        if (attempt.session_id, attempt.assignment_id, attempt.student_answer) != (
            session_id, submission.assignment_id, submission.answer,
        ):
            raise AssessmentError("Submission ID is already used for a different answer")
        return self._record(attempt)

    @staticmethod
    def _record(attempt: ExerciseAttempt) -> AssessmentRecord:
        return AssessmentRecord.model_validate({
            "attempt_id": attempt.id, "assignment_id": attempt.assignment_id,
            "submission_id": attempt.submission_id, "result": attempt.result,
            "reason": attempt.evaluation_reason,
        })

    async def evaluate(
        self, student_id: UUID, session_id: UUID, subject_id: UUID,
        submission: AnswerSubmission, evaluator: Evaluator,
    ) -> AssessmentRecord:
        assignment = await self.owned(student_id, session_id, submission.assignment_id)
        replay = await self.replay(student_id, session_id, submission)
        if replay is not None:
            return replay
        if assignment.completed_at is not None:
            raise AssessmentError("Exercise assignment is already completed")
        exercise = await self._exercise(assignment)
        await self.topic(assignment, subject_id)
        rules = self._rules(exercise)
        pattern_codes = {item.code for item in rules.error_patterns}
        catalog = await CurriculumReader(self.session).misconception_ids(exercise.topic_id, list(pattern_codes))
        if set(catalog) != pattern_codes:
            raise AssessmentError("Exercise error patterns are not in the topic catalog")
        evaluation: Evaluation = await evaluator.evaluate(submission.answer, exercise.answer_expression, rules)
        if not set(evaluation.misconception_codes) <= pattern_codes:
            raise AssessmentError("Evaluator returned an unsupported error pattern")
        attempt = ExerciseAttempt(
            exercise_id=exercise.id, assignment_id=assignment.id,
            student_id=student_id, session_id=session_id, submission_id=submission.submission_id,
            student_answer=submission.answer, result=evaluation.result,
            evaluation_reason=evaluation.reason, hints_used=0,
            misconception_codes=list(evaluation.misconception_codes), detector_version="authored-match-v1",
        )
        self.session.add(attempt)
        if evaluation.result != "ambiguous":
            assignment.completed_at = datetime.now(UTC)
        await self.session.flush()
        return self._record(attempt)
