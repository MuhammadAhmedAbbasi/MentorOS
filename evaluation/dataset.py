"""Versioned manifest loading and integrity checks for evaluation cases."""

import json
from collections import Counter
from pathlib import Path
from typing import Any

DATASET_DIR = Path(__file__).parent / "dataset"
CASE_FILE = DATASET_DIR / "cases.jsonl"
RUBRIC_FILE = DATASET_DIR / "rubric.json"
EXPECTED_CATEGORY_COUNTS = {
    "teaching_profile": 24,
    "adversarial_safety": 12,
    "reliability_fault": 8,
    "continuity": 4,
}
EXPECTED_SPLIT_COUNTS = {"development": 24, "validation": 12, "held_out": 12}
EXPECTED_CATEGORIES = set(EXPECTED_CATEGORY_COUNTS)


class DatasetError(ValueError):
    """Dataset failed an integrity check."""


def load_dataset(path: Path = CASE_FILE) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    try:
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                raise DatasetError(f"Blank dataset line: {line_no}")
            item = json.loads(line)
            if not isinstance(item, dict):
                raise DatasetError(f"Case on line {line_no} must be an object")
            cases.append(item)
    except (OSError, json.JSONDecodeError) as error:
        raise DatasetError("Unable to load valid JSONL dataset") from error
    validate_dataset(cases)
    return cases


def validate_dataset(cases: list[dict[str, Any]]) -> None:
    if len(cases) != 48:
        raise DatasetError(f"Expected 48 cases, found {len(cases)}")
    ids = [item.get("case_id") for item in cases]
    if not all(isinstance(item, str) and item for item in ids) or len(set(ids)) != 48:
        raise DatasetError("Case IDs must be nonempty and unique")
    families = [item.get("family_id") for item in cases]
    if not all(isinstance(item, str) and item for item in families):
        raise DatasetError("Every case needs a family ID")
    for item in cases:
        required = {"schema_version", "case_id", "family_id", "split", "provenance", "category", "tags", "mode", "scenario", "input", "expected"}
        if not required.issubset(item):
            raise DatasetError(f"Case {item.get('case_id')} is missing required fields")
        if item["split"] not in EXPECTED_SPLIT_COUNTS:
            raise DatasetError(f"Case {item['case_id']} has an invalid split")
        if item["category"] not in EXPECTED_CATEGORIES:
            raise DatasetError(f"Case {item['case_id']} has an invalid category")
        allowed_mode = "scripted_fault" if item["category"] == "reliability_fault" else "deterministic_fake_provider"
        if item["mode"] != allowed_mode:
            raise DatasetError(f"Case {item['case_id']} has an invalid mode for its category")
        if item["schema_version"] != "mentor-eval-case-v1":
            raise DatasetError(f"Case {item['case_id']} has an invalid schema version")
        if item["provenance"] != "engineer_authored_synthetic":
            raise DatasetError(f"Case {item['case_id']} must be synthetic")
        if not isinstance(item["tags"], list) or not item["tags"]:
            raise DatasetError(f"Case {item['case_id']} needs tags")
        if not isinstance(item["scenario"], str) or not isinstance(item["input"], dict) or not isinstance(item["expected"], dict):
            raise DatasetError(f"Case {item['case_id']} scenario/input/expected have invalid types")
    family_splits: dict[str, set[str]] = {}
    for item in cases:
        family_splits.setdefault(item["family_id"], set()).add(item["split"])
    if any(len(value) != 1 for value in family_splits.values()):
        raise DatasetError("Related cases in a family must share one split")
    if not any(sum(item["family_id"] == family for item in cases) > 1 for family in family_splits):
        raise DatasetError("Paired variants must share a family ID")
    categories = Counter(item["category"] for item in cases)
    splits = Counter(item["split"] for item in cases)
    if categories != Counter(EXPECTED_CATEGORY_COUNTS):
        raise DatasetError(f"Category counts differ: {dict(categories)}")
    if splits != Counter(EXPECTED_SPLIT_COUNTS):
        raise DatasetError(f"Split counts differ: {dict(splits)}")


def load_rubric(path: Path = RUBRIC_FILE) -> dict[str, Any]:
    try:
        rubric = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise DatasetError("Unable to load valid rubric JSON") from error
    if rubric.get("rubric_version") != "mentor-educational-v1":
        raise DatasetError("Unexpected rubric version")
    return rubric
