"""Child-process entry point. No database, credentials, or model calls are required."""

import math
import sys
from multiprocessing.connection import Connection


def evaluate_worker(
    pipe: Connection, answer: str, expected: str, variable: str | None, timeout: float,
    patterns: tuple[tuple[str, str], ...] = (),
) -> None:
    try:
        if sys.platform != "win32":
            import resource

            resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
            cpu_seconds = max(1, math.ceil(timeout))
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        from sympy import Poly

        from mentoros.domains.assessment.parser import MathInputError, parse_math

        def equivalent(left, right):
            difference = left - right
            variables = sorted(difference.free_symbols, key=str)
            return Poly(difference, *variables).is_zero if variables else difference == 0

        try:
            reference = parse_math(expected, answer_variable=variable)
            parsed_patterns = [(code, parse_math(expression, answer_variable=variable)) for code, expression in patterns]
            for index, (_code, pattern) in enumerate(parsed_patterns):
                if equivalent(pattern, reference) or any(equivalent(pattern, earlier) for _, earlier in parsed_patterns[:index]):
                    raise MathInputError("Authored error patterns must be distinct incorrect expressions")
        except MathInputError:
            pipe.send(("invalid_reference", "invalid_reference"))
            return
        try:
            candidate = parse_math(answer, answer_variable=variable)
        except MathInputError:
            pipe.send(("ambiguous", "unsupported_input"))
            return
        correct = equivalent(candidate, reference)
        matches = []
        if not correct:
            for code, pattern in parsed_patterns:
                if equivalent(candidate, pattern):
                    matches.append(code)
        pipe.send(("correct", "equivalent", ()) if correct else ("incorrect", "not_equivalent", tuple(matches)))
    except (MemoryError, RecursionError):
        pipe.send(("ambiguous", "resource_limit"))
    except (ArithmeticError, ValueError, TypeError):
        pipe.send(("ambiguous", "unsupported_input"))
    finally:
        pipe.close()
