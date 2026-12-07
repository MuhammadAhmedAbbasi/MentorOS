"""Validate actual synthetic HTTP responses against the generated OpenAPI3.1 schemas."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator  # type: ignore[import-untyped]
from openapi_spec_validator import validate

root = Path(__file__).resolve().parents[2]
specification = json.loads((root / "docs/backend-openapi.json").read_text(encoding="utf-8"))
validate(specification)
samples = json.loads((root / "backend/target/public-contract-samples.json").read_text(encoding="utf-8"))
aliases = {"ConversationTurn": "TurnResult", "ClosedSession": "SessionView", "AuthoredMessage": "MessageView"}
for name, sample in samples.items():
    schema = aliases.get(name, name)
    contract = {"$ref": f"#/components/schemas/{schema}", "components": specification["components"]}
    Draft202012Validator(contract).validate(sample)
for schema, sample in (("CreateSession", {"topicId": "20000000-0000-0000-0000-000000000001", "title": None}),
                       ("SendMessage", {"submissionId": "40000000-0000-0000-0000-000000000001",
                                        "expectedVersion": 0, "message": "Explain fractions", "requestedAction": None})):
    Draft202012Validator({"$ref": f"#/components/schemas/{schema}",
                          "components": specification["components"]}).validate(sample)
print(f"Public OpenAPI and {len(samples)} actual synthetic response instances validate")
