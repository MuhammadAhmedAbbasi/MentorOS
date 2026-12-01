"""Educational scoring boundaries and exact arithmetic, with no database or model."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from mentoros.domains.memory.mastery_policy import calculate_mastery

NOW = datetime(2026, 12, 1, tzinfo=UTC)


@pytest.mark.parametrize("result, difficulty, hints, previous, expected", [
    ("correct", 1, 0, "0", "0.060"),
    ("correct", 3, 0, "0", "0.060"),
    ("correct", 4, 0, "0", "0.080"),
    ("correct", 5, 0, "0", "0.080"),
    ("correct", 7, 0, "0", "0.080"),
    ("correct", 8, 0, "0", "0.100"),
    ("correct", 10, 0, "0", "0.100"),
    ("incorrect", 1, 0, "0.5", "0.470"),
    ("incorrect", 5, 0, "0.5", "0.460"),
    ("incorrect", 10, 0, "0.5", "0.450"),
    ("correct", 5, 1, "0.5", "0.540"),
    ("correct", 5, 3, "0.5", "0.520"),
    ("incorrect", 5, 1, "0.5", "0.480"),
    ("correct", 5, 31, "0.5", "0.503"),
    ("incorrect", 5, 15, "0.5", "0.498"),
    ("correct", 5, 0, "0.99", "1.000"),
    ("incorrect", 5, 0, "0.01", "0.000"),
    ("correct", 5, 0, "1", "1.000"),
    ("incorrect", 5, 0, "0", "0.000"),
    ("ambiguous", 5, 0, "0", "0.000"),
    ("ambiguous", 5, 2, "0.5", "0.500"),
])
def test_score_boundaries_and_weights(result, difficulty, hints, previous, expected):
    calculation = calculate_mastery(Decimal(previous), result, difficulty, hints, NOW, None)
    assert calculation.new_score == Decimal(expected)
    assert calculation.applied_delta == Decimal(expected) - Decimal(previous)
    assert Decimal(0) <= calculation.new_score <= Decimal(1)


@pytest.mark.parametrize("result, gap, expected", [
    ("correct", timedelta(days=7), "0.580"),
    ("correct", timedelta(days=7, seconds=1), "0.588"),
    ("correct", timedelta(days=30), "0.588"),
    ("incorrect", timedelta(days=30), "0.460"),
    ("ambiguous", timedelta(days=30), "0.500"),
    ("correct", timedelta(days=-1), "0.580"),
])
def test_recency_bonus_only_for_spaced_correct_evidence(result, gap, expected):
    assert calculate_mastery(Decimal("0.5"), result, 5, 0, NOW, NOW-gap).new_score == Decimal(expected)


def test_single_answer_does_not_establish_mastery_and_repeated_results_are_deterministic():
    first = calculate_mastery(Decimal(0), "correct", 5, 0, NOW, None)
    assert first.new_score < Decimal("0.3")
    assert first == calculate_mastery(Decimal(0), "correct", 5, 0, NOW, None)
    score = Decimal(0)
    for _ in range(10):
        score = calculate_mastery(score, "correct", 5, 0, NOW, NOW).new_score
    assert score == Decimal("0.800")


@pytest.mark.parametrize("score, result, difficulty, hints", [
    (Decimal("NaN"), "correct", 5, 0), (Decimal("Infinity"), "correct", 5, 0),
    (Decimal("-0.1"), "correct", 5, 0), (Decimal("1.1"), "correct", 5, 0),
    (0.5, "correct", 5, 0), (Decimal(0), "unknown", 5, 0),
    (Decimal(0), "correct", 0, 0), (Decimal(0), "correct", 11, 0),
    (Decimal(0), "correct", 5, -1),
])
def test_invalid_evidence_is_rejected(score, result, difficulty, hints):
    with pytest.raises(ValueError):
        calculate_mastery(score, result, difficulty, hints, NOW, None)


def test_naive_evidence_timestamps_are_rejected():
    with pytest.raises(ValueError, match="timezone"):
        calculate_mastery(Decimal(0), "correct", 5, 0, datetime(2026, 12, 1), None)
