"""Evidence gate shared by write policy, retrieval, and teaching decisions."""

from decimal import Decimal

CONFIRMATION_EXERCISES = 2
CONFIRMATION_CONFIDENCE = Decimal("0.600")
DETECTOR_VERSION = "authored-match-v1"


def confidence_for_support(independent_exercises: int) -> Decimal:
    if independent_exercises < 1:
        raise ValueError("A hypothesis requires supporting evidence")
    return min(Decimal("0.900"), Decimal("0.400") + Decimal("0.200") * (independent_exercises - 1))
