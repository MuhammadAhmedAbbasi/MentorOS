"""Small authored Day 6 exercise bank. This is not generated assessment content."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ExerciseSpec:
    topic_code: str
    question: str
    expected: str
    difficulty: int


EXERCISES = (
    ExerciseSpec("arithmetic", "Calculate 2 + 3 * 4.", "14", 1),
    ExerciseSpec("fractions", "Calculate 1/4 + 1/4.", "1/2", 2),
    ExerciseSpec("decimals", "Calculate 0.1 + 0.2.", "0.3", 2),
    ExerciseSpec("percentages", "What is 25 percent of 80? Give the numeric amount.", "20", 3),
    ExerciseSpec("basic_algebra", "Give an expression equivalent to 2(x + 3).", "2*x+6", 3),
    ExerciseSpec("linear_equations", "Solve 2x + 4 = 10. Give the value of x.", "3", 4),
    ExerciseSpec("systems_of_equations", "For x + y = 7 and x - y = 1, give the value of x.", "4", 6),
    ExerciseSpec("factoring", "Give an expression equivalent to (x - 3)(x + 3).", "x^2-9", 5),
    ExerciseSpec("quadratic_equations", "Give the positive solution of x^2 = 9.", "3", 7),
    ExerciseSpec("functions", "If f(x) = 2x + 1, what is f(3)?", "7", 6),
)
