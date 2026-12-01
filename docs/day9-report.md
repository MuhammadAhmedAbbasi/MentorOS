# Day 9: LLM-powered personalized teaching

## What changed

The existing Day 4 graph now supports an optional generation handler after its
unchanged deterministic `select_action` node. The standalone `/decide` API still returns
a decision only. Authenticated `/internal/v1/tutoring/generate` executes that graph and
returns the same decision plus typed `teaching_response` metadata and text.

The generator reuses the existing Ollama factory, timeout/retry helper and cancellation
behavior. Its versioned prompt includes small authorized learning-context projections,
action-specific teaching instructions, supported authored topic facts and a few recent
messages. Student/retrieved text is untrusted quoted content. Reference expressions,
answer keys, IDs, credentials, complete records and event proposals never enter the prompt.

Supported output kinds are explanation, hint, worked example, prerequisite review,
practice and diagnostic question. Output is bounded to 4,000 characters. Empty, non-text,
corrupted or too-long responses receive a clearly labeled typed fallback. The API does
not fabricate model success. Provider failures are generic to the student and sanitized
from logs. A hint for an active exercise waits for trusted question text; generated
practice is explicitly ungraded. Answer submissions stay on the SymPy assessment path.

## Flow

```text
POST /internal/v1/tutoring/generate
  -> authenticate backend caller
  -> validate request and scoped context
  -> load context
  -> diagnose mastery/prerequisites/evidence
  -> select deterministic teaching action
  -> generate_teaching_response node
  -> typed generated/fallback response (never persisted by Python)
```

## Verification

- Baseline before implementation: 293 passed; Ruff and mypy passed.
- Full suite: **316 passed, zero failures/skips**; original 210 AI cases remain active.
- Ruff and mypy pass (54 checked source/script files); `pip check` passes; no database
  driver/ORM dependencies returned.
- OpenAPI 3.1 validates. Sample requests/responses and schema regenerate reproducibly.
- Live Uvicorn loopback smoke passed health, decision, real spawned SymPy, mastery,
  misconception confirmation and an authenticated API fallback while Ollama was
  deliberately unreachable.
- Local Ollama generated typed synthetic-context responses through both the service and
  authenticated `/generate` endpoint with `qwen2.5:3b`,
  `generation_status=generated`, and `prompt_version=day9-teaching-v1`. The configured
  `qwen3.5:9b` blob failed to load with HTTP 500 and correctly returned a safe fallback.
  One successful inference does not establish math accuracy or production reliability.
- Exact commands and limits are recorded in [progress](progress.md).

## Limits

Generated prose/math is not formally verified. The existing deterministic assessment
engine remains authoritative for correctness. Only two authored misconception patterns
are available. The current context carries an active exercise ID but not its question,
so exercise-specific hint generation safely asks for the question. Java persistence,
student authentication, message storage and commit semantics are outside this service.
No Day 10 work is included.
