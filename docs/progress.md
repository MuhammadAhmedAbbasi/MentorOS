# Progress: Day 10 adaptive tutoring

The Day 10 implementation extends the verified Day 9 branch without changing backend
ownership or the original assessment/mastery/confidence algorithms. See
[Day 10 report](day10-report.md), [API contracts](api-contracts.md) and
[Java handoff](backend-handoff.md).

Baseline: clean `feature/day9-personalized-teaching` at
`4549520d1222639c57b450658f3fd22ef96953c1`; **316 passed, 0 failed/skipped in 51.53s**,
Ruff passed and mypy passed on 51 runtime modules. Created
`feature/day10-adaptive-tutoring`. Day 9 remote Actions result independently verified:
https://github.com/MuhammadAhmedAbbasi/MentorOS/actions/runs/46792707779

Implemented unified `/adapt`, the deterministic `adaptive-rules-v1` planner, a scoped
question/assignment/difficulty and author-hint contract, pure learning proposals, and an
explicit versioned synthetic scenario runner. Existing endpoints remain usable. The
hint model is restricted to reviewed approved incremental text; missing context or
solution-like/unapproved output falls back. Java still owns every authoritative write.

## Day 10 verification

All required commands were executed with `.venv/Scripts/python.exe` (Python 3.12).

| Actual check | Result |
|---|---|
| `python -m pytest -q` | **387 passed, zero failures/skips in 46.69s** |
| Focused Day 10 tests | **71 passed**; all Day 9 tests remain active |
| `python -m ruff check src tests scripts` | Passed |
| `python -m mypy src/mentoros_ai scripts` | Passed; 60 source/script files (56 runtime modules) |
| `python -m pip check` | Passed |
| `python scripts/demo_ai.py` | Passed; prior demonstration retained |
| `python scripts/demo_adaptive.py` | Passed; five API turns, explicit simulated snapshots, .400/.600 support and .240 final proposed score |
| `python scripts/smoke_server.py` | Passed; real Uvicorn HTTP includes `/adapt` and spawned SymPy, plus existing endpoints and generation fallback |
| `python scripts/export_contracts.py` | Passed; OpenAPI and synthetic JSON examples regenerated |
| Original policy AST comparison against Day 9 | Passed; parser/worker/evaluator, mastery calculation/service, confidence/evidence, strategy and LLM helpers unchanged |
| Dependency import boundary | Passed; no SQLAlchemy, Alembic, asyncpg or psycopg installed |
| Optional live `demo_adaptive.py --live` | Passed with explicit `LLM_MODEL=qwen2.5:3b`, timeout 30s, retries 0; explanation and worked example both `generated`; final simulated score .240 |

A fresh Day 10 wheel was built with `pip wheel --no-deps --wheel-dir dist .` and
force-installed. Runtime import location was verified as `site-packages`; package
dependency checks passed. The full suite was then rerun against that installed wheel: **387 passed, zero skips in 52.18s**.
No live model is required for tests or CI. Optional live inference demonstrates two
responses, not general teaching accuracy, semantic safety or production reliability.
Docker was not rebuilt in this milestone.

The new endpoint returns uncommitted proposals only. An inline snapshot is not certified
fresh; Java must enforce version/replay/transaction rules. Exact approved author hints
restrict active-exercise generation but still need author review. No automatic
misconception resolution was invented. Day 11 has not been started.

Day 10 implementation commit `ce3536fa79ac5a057224d9af5558172e9ec769d0` was pushed and
its GitHub Actions run was independently verified **completed/success**, including
pytest, both demos, HTTP smoke, OpenAPI artifact drift and ORM independence:
https://github.com/MuhammadAhmedAbbasi/MentorOS/actions/runs/46796344727
The subsequent documentation-only verification record does not change the implementation.

## Day 9 historical verification record

The following section records the preceding milestone and its original checks. Its
active-exercise hint limitation is superseded by the Day 10 trusted hint contract above.

# Day 9 personalized teaching

## Branch and baseline

- Starting branch was `refactor/standalone-ai-service` at reviewed commit
  `18fe66cc30d7b5a65afb386e6a6f2cc2537f9b91`, clean before work.
- Created `feature/day9-personalized-teaching`; Day 8 feature history remains unchanged.
- Current baseline before Day 9 edits: **293 passed, zero failures/skips in 39.71s**;
  Ruff and mypy passed across 46 source files.
- Day 8 source remains recoverable at `archive/day8-integrated-8d08703`.

## Implementation

- Extended the existing LangGraph with `generate_teaching_response`, after deterministic
  `select_action`. `/decide` remains decision-only. `/generate` runs the same graph.
  Explicit answer routing remains assessment-only; no answer-feedback LLM path was added.
- Added versioned `TeachingContent` with kind, bounded text, topic, generated/fallback/
  unavailable status, configured model, prompt version and explicit fallback reason.
- Added system/action prompts. Only scoped mastery, weak prerequisites, bounded recent
  chat, current student question and evidence-gated pattern labels are projected. Learner
  text is quoted as untrusted input. IDs, service credentials, events, exercise keys and
  reference expressions are excluded.
- Reused `get_chat_model` and `invoke_chat_model`; no new provider. Timeouts/retries are
  bounded and cancellation propagates. Empty, non-text, malformed, replacement-character
  or >4,000-character output gets a labeled fallback. Provider errors do not expose their
  exception text or prompt. Deterministic endpoints never create a model call.
- Hints for active exercises safely request the trusted exercise question because the
  current context contract only supplies an exercise ID. Practice is labeled ungraded and
  never becomes an authoritative assignment. Unsupported/missing context has a typed
  unavailable response.
- Added safe authored topic facts for fractions/distribution to guide the LLM. Generated
  math prose is still not formally proven by SymPy; only existing trusted assessment
  results are verified mathematical evidence.
- `/internal/v1/tutoring/generate` is implemented, authenticated and documented in the
  regenerated OpenAPI. Added sample request/response. `/decide` response remains compatible.
- Demo now exercises fake-model generation and the real assessment/mastery/misconception
  proposal flow. No persistence is claimed.

## Verification status

Final verification was run in the installed standalone Python 3.12 environment.

| Executed check | Result |
|---|---|
| `python -m pytest -q` against the installed wheel | **316 passed, 0 failed, 0 skipped in 39.75s** |
| Generation tests | **23 passed**, including all actions, prompt context, injection strings, private key omission, failure/timeout/cancellation, student isolation, API auth, and answer path |
| Ruff (`src tests scripts`) | Passed |
| mypy (`src/mentoros_ai scripts`) | Passed; 54 files |
| `python -m pip check` | Passed; no broken requirements |
| No ORM dependency import check | Passed; SQLAlchemy, Alembic, asyncpg, psycopg absent |
| OpenAPI 3.1 validation | Passed; regenerated artifact matches exporter |
| Demo with injected fake LLM | Passed; generated typed explanation and two-exercise .400 -> .600 adaptation |
| Live Ollama model discovery | `qwen3.5:9b`, `qwen3.5:4b`, `qwen2.5:3b`, and others listed by local Ollama |
| Live `qwen3.5:9b` inference | **Not available**: Ollama returned 500, ?unable to load model? for its local blob |
| Live `qwen2.5:3b` inference via service and authenticated `/generate` route | Passed; returned a typed generated explanation using synthetic fractions context |
| Normal tests / CI | Fake chat models only; no live Ollama dependency |

The successful live call produced `generation_status: generated`, model `qwen2.5:3b`,
and prompt version `day9-teaching-v1`. The call was also exercised through the
authenticated `/internal/v1/tutoring/generate` route. This verifies one local inference,
not general mathematical accuracy, latency under load or production reliability. The configured
`qwen3.5:9b` model is installed but currently cannot load in the user's Ollama runtime.

## Known limits and Day 10

- No trusted exercise question is available in context, so active-exercise hints return
  safe fallback content. Backend must add an authorized question-text contract before
  exercise-specific hinting is enabled.
- LLM-generated mathematical prose is not formally checked. Trusted authored exercises
  and correctness remain with the existing restricted parser/evaluator. Day 11 should
  add golden correctness/relevance, leakage and injection evaluations.
- Practice prompts are ungraded and are not assigned/stored. Generated content and chat
  are not persisted. A backend must store messages/decisions only after its own commit.
- Only two authored misconception patterns exist. Confirmation remains heuristic and
  response-pattern evidence, not a diagnosis.
- Post-Day-9 wheel build and force reinstall passed; the complete test suite ran against
  the installed `site-packages` wheel.
- Docker build was not rerun; Docker Hub base-image authentication was unavailable during
  the preceding extraction verification.
- No remote CI result is claimed for this unpublished Day 9 branch. Verify GitHub Actions
  after publication.

Day 9 keeps the Day 8 standalone boundaries and is ready for Day 10 adaptive integration.
Day 10 has not been started.
