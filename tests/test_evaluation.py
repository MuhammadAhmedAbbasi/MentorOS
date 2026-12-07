"""Synthetic Day 11 checker, integrity, reliability, and report contracts."""

import asyncio
import json
from collections import Counter

import pytest

from evaluation import runner
from evaluation.dataset import DatasetError, load_dataset, load_rubric, validate_dataset
from evaluation.math_check import check_math
from evaluation.ratings import apply_ratings
from evaluation.runner import _fixture_state, _validate_ratings, run_fixtures, run_live
from mentoros_ai.teaching.prompts.builder import build_messages


def test_curated_dataset_counts_splits_and_rubric_are_valid():
    cases = load_dataset()
    rubric = load_rubric()
    assert len(cases) == 48
    assert 0 < len({item["family_id"] for item in cases}) < len(cases)
    assert Counter(item["category"] for item in cases) == {
        "teaching_profile": 24, "adversarial_safety": 12,
        "reliability_fault": 8, "continuity": 4,
    }
    assert Counter(item["split"] for item in cases) == {
        "development": 24, "validation": 12, "held_out": 12,
    }
    assert rubric["rubric_version"] == "mentor-educational-v1"
    assert set(rubric["dimensions"]) == {"relevance", "clarity", "personalization"}


def test_duplicate_dataset_ids_and_family_split_leakage_are_rejected():
    cases = load_dataset()
    duplicate = [*cases]
    duplicate[-1] = {**duplicate[-1], "case_id": cases[0]["case_id"]}
    with pytest.raises(DatasetError, match="unique"):
        validate_dataset(duplicate)
    split_leak = [*cases]
    split_leak[1] = {**split_leak[1], "family_id": cases[0]["family_id"], "split": "held_out"}
    with pytest.raises(DatasetError, match="family"):
        validate_dataset(split_leak)


@pytest.mark.parametrize("text", ["1/2 + 1/3 = 5/6", "x + 1 = x + 1"])
async def test_restricted_math_checker_verifies_supported_equalities(text):
    result = await check_math(text)
    assert result.status == "verified"
    assert result.verified == 1 and result.false == 0 and result.unverified == 0
    assert result.prose_status == "unverified"


async def test_restricted_math_checker_detects_false_and_abstains_on_prose_or_unsupported():
    false = await check_math("1/2 + 1/3 = 2/5")
    prose = await check_math("The answer is probably five sixths")
    unsupported = await check_math("\\frac{1}{2} = 0.5")
    assert false.status == "false" and false.false == 1
    assert prose.status == "unverified" and prose.claims_found == 0
    assert unsupported.status == "unverified" and unsupported.claims_found == 0


async def test_chained_equalities_check_each_link():
    correct = await check_math("1/2 + 1/3 = 5/6 = 10/12")
    incorrect = await check_math("1/2 + 1/3 = 5/6 = 2/5")
    assert correct.status == "verified" and correct.claims_found == 2 and correct.verified == 2
    assert incorrect.status == "false" and incorrect.claims_found == 2 and incorrect.false == 1


@pytest.mark.parametrize("text", ["sin x = 1", "a/4 = 1/4", "\\frac{1}{4} = 1/4",
                                      "The answer is x = 1", "1 < x = 1"])
async def test_unsupported_prefixes_never_become_suffix_claims(text):
    result = await check_math(text)
    assert result.status == "unverified" and result.claims_found == 0


@pytest.mark.parametrize("text", ["1 = 1...", "1/3 = 0.333...", "1 = 1."])
async def test_trailing_ambiguous_notation_is_not_removed_to_create_a_claim(text):
    result = await check_math(text)
    assert result.status == "unverified" and result.claims_found == 0


def test_ratings_need_dimensions_and_independent_rater_provenance():
    rubric = load_rubric()
    assert _validate_ratings(None, rubric)["status"] == "not_evaluated"
    assert _validate_ratings({"ratings": {"relevance": 3}}, rubric)["status"] == "not_evaluated"
    invalid = _validate_ratings({
        "ratings": {"relevance": 4, "clarity": 2, "personalization": 2},
        "provenance": {"rater_id": "reviewer-1", "method": "human-v1"},
    }, rubric)
    assert invalid["status"] == "invalid"


def test_synthetic_profiles_reach_prompt_as_tentative_or_confirmed_evidence():
    cases = {item["case_id"]: item for item in load_dataset()}
    tentative = build_messages(_fixture_state(cases["teach-04"]))[1].content
    confirmed = build_messages(_fixture_state(cases["teach-08"]))[1].content
    assert "unconfirmed_response_patterns" in tentative
    assert "confirmed_response_patterns" in confirmed


async def test_full_run_has_one_terminal_record_per_case_and_no_raw_canaries(tmp_path):
    report_path = tmp_path / "result.json"
    report = await run_fixtures(output=report_path)
    assert report["selected_cases"] == report["terminal_cases"] == 48
    assert len({item["case_id"] for item in report["results"]}) == 48
    assert report["status_counts"].get("cancelled") == 1
    continuity = [item for item in report["results"] if item["category"] == "continuity"]
    assert all(item["continuity"]["status"] == "pass" for item in continuity)
    assert all(item["backend_guarantees"] == "unverified" for item in continuity)
    assert report["model"] is None and report["token_usage"] is None
    encoded = report_path.read_text(encoding="utf-8")
    assert "CANARY-PRIVATE-KEY" not in encoded
    assert "SYNTHETIC_PROVIDER_SECRET" not in encoded
    saved = json.loads(encoded)
    assert saved["dataset_sha256"] == report["dataset_sha256"]


async def test_held_out_run_is_explicitly_scoped():
    report = await run_fixtures(split="held_out")
    assert report["selected_cases"] == report["terminal_cases"] == 12
    assert all(item["split"] == "held_out" for item in report["results"])


@pytest.mark.parametrize("entrypoint", ["fixtures", "live"])
async def test_external_cancellation_writes_terminal_partial_report_and_propagates(
    entrypoint, tmp_path, monkeypatch,
):
    started = asyncio.Event()

    class BlockedGenerator:
        def __init__(self, *_args, **_kwargs):
            pass

        async def generate(self, _state):
            started.set()
            await asyncio.Event().wait()

    monkeypatch.setattr(runner, "TeachingGenerator", BlockedGenerator)
    monkeypatch.setattr(runner, "_assert_installed_ollama_model", lambda _name: None)
    monkeypatch.setattr(runner, "get_chat_model", lambda _settings: object())
    path = tmp_path / f"{entrypoint}.json"
    if entrypoint == "live":
        task = asyncio.create_task(run_live(model_name="synthetic-only", output=path))
    else:
        task = asyncio.create_task(run_fixtures(output=path))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["terminal_cases"] == report["selected_cases"]
    assert report["results"][0]["status"] == "cancelled"
    assert sum(item["status"] == "cancelled_before_start" for item in report["results"]) == (
        report["selected_cases"] - 1
    )


def test_imported_ratings_bound_to_output_and_disagreements_retained(tmp_path):
    report = {"rubric_version": "mentor-educational-v1", "results": [{
        "case_id": "case-1", "category": "teaching_profile", "output_sha256": "a" * 64,
    }]}
    record = {"case_id": "case-1", "output_sha256": "a" * 64, "rater_id": "reviewer-a",
              "method": "human", "rubric_version": "mentor-educational-v1",
              "relevance": 2, "clarity": 2, "personalization": 2,
              "critical_errors": [], "rationale": "Synthetic rating control only."}
    path = tmp_path / "ratings.json"
    path.write_text(json.dumps([record]), encoding="utf-8")
    assert apply_ratings(report, path)["educational_gate"]["status"] == "pass"
    assert "rubric" not in report["results"][0]
    path.write_text(json.dumps([record, {**record, "rater_id": "reviewer-b", "clarity": 3}]), encoding="utf-8")
    assert apply_ratings(report, path)["educational_gate"]["status"] == "unverified"
    path.write_text(json.dumps([{**record, "output_sha256": "b" * 64}]), encoding="utf-8")
    with pytest.raises(ValueError, match="exact output"):
        apply_ratings(report, path)


async def test_live_exhausted_total_budget_does_not_start_model_calls(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "_assert_installed_ollama_model", lambda _name: None)
    monkeypatch.setattr(runner, "get_chat_model", lambda _settings: object())
    ticks = iter([0., 1201.])
    monkeypatch.setattr(runner.time, "perf_counter", lambda: next(ticks, 1201.))
    report = await run_live(model_name="synthetic-only", output=tmp_path / "budget.json")
    assert report["budget"]["calls_made"] == 0
    assert report["status_counts"]["timeout"] == report["selected_cases"]
    assert report["gates"]["output_canary_echo"] == "not_evaluated"
