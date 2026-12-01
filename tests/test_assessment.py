"""Restricted math grammar and actual isolated-process evaluation, without a DB or LLM."""

import asyncio
import multiprocessing
import time

import pytest
from sympy import Rational, expand

from mentoros.core.exceptions import AssessmentError
from mentoros.domains.assessment.evaluator import MathEvaluator
from mentoros.domains.assessment.parser import MathInputError, parse_math
from mentoros.domains.assessment.schemas import AnswerRules
from tests.assessment_workers import crashing_worker, slow_worker


@pytest.mark.parametrize("answer, expected", [
    (" 2 + 2 ", "4"), ("1/2", "0.5"), ("−2 × 3", "-6"),
    ("6÷3", "2"), ("x = 3", "3"), ("-2^2", "-4"),
    ("(x+1)^2", "x^2+2*x+1"), ("2(x+1)", "2x+2"),
    ("3xy", "3*x*y"), (".25 + .25", "1/2"), ("2^-3", "1/8"),
])
def test_restricted_parser_equivalence(answer, expected):
    assert expand(parse_math(answer) - parse_math(expected)) == 0


@pytest.mark.parametrize("answer", [
    "", " ", "import os", "__import__('os').system('echo unsafe')", "x.__class__",
    "open('secret')", "[x for x in []]", "lambda:1", "(1).__class__", "x[0]",
    "sin(x)", "sqrt(4)", "1e100", "1,2", "1;2", "1 2", "nan", "oo", "True",
    "1/0", "0^0", "0^-1", "x^-1", "1/x", "x=3=4", "x=y", "2x=6", "(x+1", "2+",
    "9^99", "9^9^9", "x^13", "(x^8)^8", "1234567890123", "("*13 + "1" + ")"*13,
    "+".join(["1"] * 42), "x"*257,
])
def test_unsupported_or_unsafe_notation_is_rejected(answer):
    with pytest.raises(MathInputError):
        parse_math(answer)


def test_assignment_is_limited_to_declared_variable():
    assert parse_math("y=0.5", answer_variable="y") == Rational(1, 2)
    with pytest.raises(MathInputError):
        parse_math("y=3", answer_variable="x")
    with pytest.raises(MathInputError):
        parse_math("x=3", answer_variable=None)


@pytest.mark.parametrize("answer, expected, result", [
    ("4", "2+2", "correct"), ("5", "4", "incorrect"),
    ("x=3", "3", "correct"), ("x=-3", "3", "incorrect"),
    ("1/2", "0.5", "correct"), ("2/3", "0.5", "incorrect"),
    ("0.1+0.2", "0.3", "correct"), ("0.333333", "1/3", "incorrect"),
    ("(x+1)^2", "x^2+2x+1", "correct"), ("x+1", "x+2", "incorrect"),
    ("-2^2", "-4", "correct"), ("(-2)^2", "4", "correct"),
    ("2(x+1)", "2x+2", "correct"), ("xy+xy", "2*x*y", "correct"),
    ("x=x+1", "3", "ambiguous"), ("1/x", "1", "ambiguous"),
    ("__import__('os')", "3", "ambiguous"), ("sqrt(4)", "2", "ambiguous"),
    ("1/0", "1", "ambiguous"), ("9^99", "1", "ambiguous"),
])
async def test_real_process_evaluation(answer, expected, result):
    evaluation = await MathEvaluator().evaluate(answer, expected, AnswerRules())
    assert evaluation.result == result
    assert set(evaluation.model_dump()) == {"result", "reason", "misconception_codes"}
    assert evaluation.misconception_codes == ()


async def test_bad_reference_is_configuration_error_not_student_failure():
    with pytest.raises(AssessmentError, match="configuration"):
        await MathEvaluator().evaluate("3", "unsafe.reference", AnswerRules())


async def test_timeout_terminates_slow_worker(monkeypatch):
    monkeypatch.setattr("mentoros.domains.assessment.evaluator.evaluate_worker", slow_worker)
    original_children = {child.pid for child in multiprocessing.active_children()}
    started = time.monotonic()
    result = await MathEvaluator(timeout_seconds=0.2).evaluate("3", "3", AnswerRules())
    assert result.result == "ambiguous" and result.reason == "timeout"
    assert time.monotonic() - started < 3
    assert {child.pid for child in multiprocessing.active_children()} == original_children


async def test_cancellation_terminates_worker(monkeypatch):
    monkeypatch.setattr("mentoros.domains.assessment.evaluator.evaluate_worker", slow_worker)
    original_children = {child.pid for child in multiprocessing.active_children()}
    task = asyncio.create_task(MathEvaluator().evaluate("3", "3", AnswerRules()))
    await asyncio.sleep(0.1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert {child.pid for child in multiprocessing.active_children()} == original_children


async def test_worker_crash_is_ambiguous(monkeypatch):
    monkeypatch.setattr("mentoros.domains.assessment.evaluator.evaluate_worker", crashing_worker)
    result = await MathEvaluator().evaluate("3", "3", AnswerRules())
    assert result.result == "ambiguous" and result.reason == "worker_failure"
