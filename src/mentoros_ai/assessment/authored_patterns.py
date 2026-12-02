"""Authored wrong-answer signatures. A match is evidence of a pattern, not proof of its cause."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PatternExercise:
    slug: str
    topic_code: str
    misconception_code: str
    description: str
    question: str
    expected: str
    wrong_expression: str
    difficulty: int


PATTERN_EXERCISES = (
    PatternExercise(
        "fraction-add-a", "fractions", "add_numerators_and_denominators",
        "Responses repeatedly match adding numerators and denominators separately when adding fractions.",
        "Calculate 1/2 + 1/3. Give a fraction or an exact expression.", "5/6", "2/5", 3,
    ),
    PatternExercise(
        "fraction-add-b", "fractions", "add_numerators_and_denominators",
        "Responses repeatedly match adding numerators and denominators separately when adding fractions.",
        "Calculate 2/3 + 1/4. Give a fraction or an exact expression.", "11/12", "3/7", 4,
    ),
    PatternExercise(
        "distribute-a", "basic_algebra", "partial_distribution",
        "Responses repeatedly match multiplying the first term inside parentheses but leaving the second unchanged.",
        "Expand 3(x + 4).", "3*x+12", "3*x+4", 4,
    ),
    PatternExercise(
        "distribute-b", "basic_algebra", "partial_distribution",
        "Responses repeatedly match multiplying the first term inside parentheses but leaving the second unchanged.",
        "Expand 2(x + 5).", "2*x+10", "2*x+5", 5,
    ),
)
