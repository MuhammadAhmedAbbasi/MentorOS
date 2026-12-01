"""Bounded process evaluation with cancellation and concurrency limits.

The wall-clock limit covers process startup and evaluation. On Unix the worker
also has CPU/address-space limits; Windows relies on the bounded grammar and a
terminable process. Only structured, key-free results cross back to the graph.
"""

import asyncio
import multiprocessing
import threading
import time

from mentoros.core.config import get_settings
from mentoros.core.exceptions import AssessmentError
from mentoros.domains.assessment.schemas import AnswerRules, Evaluation
from mentoros.domains.assessment.worker import evaluate_worker


def _run_worker(
    answer: str, expected: str, variable: str | None, timeout: float, stopped: threading.Event,
    patterns: tuple[tuple[str, str], ...] = (),
) -> tuple[str, str] | tuple[str, str, tuple[str, ...]]:
    context = multiprocessing.get_context("spawn")
    receive, send = context.Pipe(duplex=False)
    process = context.Process(target=evaluate_worker, args=(send, answer, expected, variable, timeout, patterns))
    started = False
    try:
        deadline = time.monotonic() + timeout
        process.start()
        started = True
        send.close()
        while not stopped.is_set():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return "ambiguous", "timeout"
            if receive.poll(min(0.02, remaining)):
                try:
                    return receive.recv()
                except EOFError:
                    return "ambiguous", "worker_failure"
            if not process.is_alive():
                return "ambiguous", "worker_failure"
        return "ambiguous", "timeout"
    finally:
        if started:
            if process.is_alive():
                process.terminate()
            process.join(timeout=1)
            if process.is_alive():
                process.kill()
                process.join()
            process.close()
        receive.close()
        send.close()


class MathEvaluator:
    def __init__(self, *, timeout_seconds: float | None = None):
        self.timeout = timeout_seconds if timeout_seconds is not None else get_settings().sympy_timeout_seconds
        if not 0 < self.timeout <= 30:
            raise ValueError("Assessment timeout must be between 0 and 30 seconds")
        self._slots = asyncio.Semaphore(2)

    async def evaluate(self, answer: str, expected: str, rules: AnswerRules) -> Evaluation:
        stopped = threading.Event()
        deadline = time.monotonic() + self.timeout
        try:
            await asyncio.wait_for(self._slots.acquire(), timeout=self.timeout)
        except TimeoutError:
            return Evaluation(result="ambiguous", reason="timeout")
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return Evaluation(result="ambiguous", reason="timeout")
            task = asyncio.create_task(asyncio.to_thread(
                _run_worker, answer, expected, rules.answer_variable, remaining, stopped,
                tuple((item.code, item.expression) for item in rules.error_patterns),
            ))
            try:
                outcome = await asyncio.shield(task)
            except asyncio.CancelledError:
                stopped.set()
                await asyncio.shield(task)
                raise
        finally:
            self._slots.release()
        result, reason = outcome[:2]
        if result == "invalid_reference":
            raise AssessmentError("Exercise answer configuration is unsupported")
        return Evaluation.model_validate({
            "result": result, "reason": reason,
            "misconception_codes": outcome[2] if len(outcome) == 3 else (),
        })
