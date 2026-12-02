"""Run the offline MentorOS evaluation CLI."""

import argparse
import asyncio
import json
from pathlib import Path

from evaluation.dataset import load_dataset, load_rubric
from evaluation.ratings import apply_ratings
from evaluation.runner import run_fixtures, run_live


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline synthetic MentorOS evaluation")
    subparsers = parser.add_subparsers(dest="command", required=True)
    check = subparsers.add_parser("validate", help="validate dataset and rubric integrity")
    check.add_argument("--dataset", type=Path)
    run = subparsers.add_parser("fixtures", help="run deterministic fixture/checker controls")
    run.add_argument("--split", choices=["development", "validation", "held_out"])
    run.add_argument("--output", type=Path, default=Path("evaluation-report.json"))
    live = subparsers.add_parser("live", help="run bounded evaluation with an installed local Ollama model")
    live.add_argument("--model", required=True, help="exact installed Ollama model name; no downloads")
    live.add_argument("--split", choices=["development", "validation", "held_out"])
    live.add_argument("--output", type=Path, default=Path("evaluation-live-report.json"))
    live.add_argument("--retain-synthetic-outputs", action="store_true",
                      help="explicitly retain only this curated synthetic run's text for human review")
    ratings = subparsers.add_parser("ratings", help="import independent human ratings bound to output hashes")
    ratings.add_argument("--report", type=Path, required=True)
    ratings.add_argument("--ratings", type=Path, required=True)
    ratings.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "ratings":
        annotated = apply_ratings(json.loads(args.report.read_text(encoding="utf-8")), args.ratings)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(annotated, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(annotated["educational_gate"]))
        return 0
    if args.command == "validate":
        cases = load_dataset(args.dataset) if args.dataset else load_dataset()
        rubric = load_rubric()
        print(json.dumps({"valid": True, "cases": len(cases), "rubric": rubric["rubric_version"]}))
        return 0
    if args.command == "live":
        report = asyncio.run(run_live(
            model_name=args.model, split=args.split, output=args.output,
            retain_synthetic_outputs=args.retain_synthetic_outputs,
        ))
    else:
        report = asyncio.run(run_fixtures(split=args.split, output=args.output))
    print(json.dumps({
        "report": str(args.output), "selected": report["selected_cases"],
        "terminal": report["terminal_cases"], "failures": report["failure_categories"],
    }))
    return 0 if report["terminal_cases"] == report["selected_cases"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
