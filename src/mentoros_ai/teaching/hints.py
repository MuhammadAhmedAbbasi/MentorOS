"""Conservative hint projection; semantic safety still requires authored backend review."""

import re

from mentoros_ai.contracts.exercises import ExerciseQuestion

_SOLUTION = re.compile(
    r"\b(answer|solution|equals|equal to|result|therefore|finally|solve[ds]?)\b|[=+*/^<>\\]",
    re.IGNORECASE,
)


def approved_hints(question: ExerciseQuestion) -> tuple[str, ...]:
    # Never execute or parse authored hint text. Deliberately exclude numeric
    # hints and common full-solution phrasing before prompting or displaying.
    return tuple(hint for hint in question.safe_hints if (
        hint == hint.strip() and not any(char.isnumeric() or ord(char) < 32 for char in hint)
        and not _SOLUTION.search(hint)
    ))
