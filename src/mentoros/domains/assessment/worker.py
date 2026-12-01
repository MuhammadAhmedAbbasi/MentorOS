"""Child-process entry point. No database, credentials, or model calls are required."""

import math
import sys
from multiprocessing.connection import Connection


def evaluate_worker(
    pipe: Connection, answer: str, expected: str, variable: str | None, timeout: float,
) -> None:
    try:
        if sys.platform != "win32":
            import resource

            resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
            cpu_seconds = max(1, math.ceil(timeout))
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        from sympy import Poly

        from mentoros.domains.assessment.parser import MathInputError, parse_math

        try:
            reference = parse_math(expected, answer_variable=variable)
        except MathInputError:
            pipe.send(("invalid_reference", "invalid_reference"))
            return
        try:
            candidate = parse_math(answer, answer_variable=variable)
        except MathInputError:
            pipe.send(("ambiguous", "unsupported_input"))
            return
        difference = candidate - reference
        variables = sorted(difference.free_symbols, key=str)
        equivalent = Poly(difference, *variables).is_zero if variables else difference == 0
        pipe.send(("correct", "equivalent") if equivalent else ("incorrect", "not_equivalent"))
    except (MemoryError, RecursionError):
        pipe.send(("ambiguous", "resource_limit"))
    except (ArithmeticError, ValueError, TypeError):
        pipe.send(("ambiguous", "unsupported_input"))
    finally:
        pipe.close()
