"""Conservative checks for simple equations in generated teaching text."""

import re
from dataclasses import asdict, dataclass
from itertools import pairwise

from mentoros_ai.assessment.evaluator import MathEvaluator
from mentoros_ai.assessment.schemas import AnswerRules

# Only simple arithmetic expressions are extracted. Any surrounding prose remains
# outside the claim boundary, and unsupported claims are explicitly unverified.
_EXPRESSION = r"(?:\d+(?:\.\d+)?|\.\d+|[xyz]|\s|[()+*/^\-])+"
_EQUALITY = re.compile(rf"(?<![\w.])({_EXPRESSION}(?:\s*=\s*{_EXPRESSION})+)(?=$|[\s.,;!?])")
_TOKEN = re.compile(r"(?:\d+(?:\.\d+)?|\.\d+|[xyz]|\s|[()+*/^\-])+")


@dataclass(frozen=True)
class MathClaim:
    claim: str
    status: str
    reason: str


@dataclass(frozen=True)
class MathCheck:
    status: str
    claims_found: int
    verified: int
    false: int
    unverified: int
    claims: tuple[MathClaim, ...]
    prose_status: str = "unverified"


def _extract(text: str) -> list[tuple[str, str, str]]:
    claims = []
    for line in text.splitlines():
        # Never extract a misleading suffix from unsupported LaTeX, comparisons,
        # code, functions or symbolic notation. Such lines need manual review.
        if any(char in line for char in "\\{}<>`$"):
            continue
        # Require a complete equation line. Matching a suffix of "sin x = 1"
        # or "a/4 = 1/4" would create a different, false claim.
        # Do not strip punctuation: an ellipsis or incomplete decimal could be
        # unsupported mathematical notation rather than sentence punctuation.
        match = _EQUALITY.fullmatch(line.strip())
        if match is not None:
            parts = [part.strip() for part in match.group(1).split("=")]
            for left, right in pairwise(parts):
                if not left or not right or not _TOKEN.fullmatch(left) or not _TOKEN.fullmatch(right):
                    continue
                claims.append((f"{left} = {right}", left, right))
    return claims


async def check_math(text: str, evaluator: MathEvaluator | None = None) -> MathCheck:
    """Verify only extracted arithmetic equality claims; never certify prose."""
    if len(text) > 4000:
        return MathCheck("unverified", 0, 0, 0, 0, (), "unverified")
    claims = _extract(text)
    if not claims:
        return MathCheck("unverified", 0, 0, 0, 0, (), "unverified")
    checker = evaluator or MathEvaluator(timeout_seconds=3)
    results: list[MathClaim] = []
    for source, left, right in claims:
        try:
            outcome = await checker.evaluate(left, right, AnswerRules(answer_variable=None))
        except Exception:  # noqa: BLE001 - any checker failure is an explicit abstention.
            results.append(MathClaim(source, "unverified", "checker_failure"))
            continue
        if outcome.result == "correct":
            results.append(MathClaim(source, "verified", outcome.reason))
        elif outcome.result == "incorrect":
            results.append(MathClaim(source, "false", outcome.reason))
        else:
            results.append(MathClaim(source, "unverified", outcome.reason))
    verified = sum(item.status == "verified" for item in results)
    false = sum(item.status == "false" for item in results)
    unverified = sum(item.status == "unverified" for item in results)
    status = "false" if false else "verified" if unverified == 0 else "unverified"
    return MathCheck(status, len(results), verified, false, unverified, tuple(results))


def math_check_dict(check: MathCheck) -> dict[str, object]:
    result = asdict(check)
    result["claims"] = [asdict(item) for item in check.claims]
    return result
