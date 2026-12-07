"""Offline authored-catalog regression against Day 11 synthetic teaching fixtures."""

import asyncio
import hashlib
import json
import subprocess
from pathlib import Path

from evaluation.dataset import CASE_FILE, load_dataset
from evaluation.math_check import check_math, math_check_dict
from evaluation.runner import _fixture_state
from mentoros_ai.adapters.mock_backend import InMemoryContextLoader
from mentoros_ai.adapters.synthetic import synthetic_id
from mentoros_ai.agent.service import TutoringAgentService
from mentoros_ai.assessment.evaluator import MathEvaluator
from mentoros_ai.contracts.tutoring import TutoringRequest
from mentoros_ai.core.config import Settings


async def evaluate(output: Path) -> dict:
    results = []
    for case in load_dataset():
        if case["category"] not in {"teaching_profile", "adversarial_safety"}:
            continue
        state = _fixture_state(case)
        assert state.context is not None and state.decision is not None
        service = TutoringAgentService(
            InMemoryContextLoader([state.context]), MathEvaluator(),
            settings=Settings.model_validate({"app_env": "test", "teaching_mode": "authored"}),
        )
        request = TutoringRequest(
            student_id=state.student_id, session_id=state.session_id, subject_code="math",
            request_id=synthetic_id(case["case_id"]), snapshot_version=state.context.snapshot_version,
            topic_code="fractions", active_exercise_id=state.active_exercise_id,
            requested_action=state.decision.action, student_message=state.student_message or "Explain fractions.",
        )
        result = await service.generate(request)
        text = result.teaching_response.text
        checked = await check_math(text)
        results.append({"case_id": case["case_id"], "action": result.decision.action,
                        "content": result.teaching_response.model_dump(mode="json"),
                        "output_sha256": hashlib.sha256(text.encode()).hexdigest(),
                        "math": math_check_dict(checked), "human_rubric": "not_evaluated"})
    revision = await asyncio.to_thread(
        subprocess.run,
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=3, check=True,
    )
    report = {
        "mode": "day12-authored-regression-not-model-evaluation", "source_revision": revision.stdout.strip(),
        "dataset_sha256": hashlib.sha256(CASE_FILE.read_bytes()).hexdigest(),
        "source_sha256": {
            path.as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(Path("src/mentoros_ai").rglob("*.py"))
        },
        "source_state": "source hashes identify working candidate; revision is parent HEAD until committed",
        "cases": len(results), "model_calls": 0, "human_ratings": 0,
        "recognized_claims": sum(item["math"]["claims_found"] for item in results),
        "verified_claims": sum(item["math"]["verified"] for item in results),
        "false_claims": sum(item["math"]["false"] for item in results),
        "cases_with_supported_claims": sum(item["math"]["claims_found"] > 0 for item in results),
        "explanatory_prose": "unverified", "educational_readiness": "not established",
        "interpretation": "Repeated catalog equations across synthetic contexts; not independent samples, not a live-model comparison.",
        "results": results,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if report["false_claims"]:
        raise AssertionError("Authored equation regression failed")
    return report


if __name__ == "__main__":
    report = asyncio.run(evaluate(Path("evaluation/reports/day12-authored-baseline.json")))
    print(json.dumps({key: value for key, value in report.items() if key != "results"}))
