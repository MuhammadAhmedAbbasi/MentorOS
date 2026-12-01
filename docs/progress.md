# Progress: standalone AI extraction after Day 8

## Preservation and baseline

- Source branch `feature/day8-learning-memory` was clean at
  `8d08703c3a6122cd916ec06bdeffa16ac7794e44`.
- Executed baseline with Python 3.12.8, PostgreSQL available, `CI=true`:
  **307 passed, 0 failed, 0 skipped in 133.06s**. Ruff passed; mypy passed on 49 files.
- Created annotated recovery tag `archive/day8-integrated-8d08703`, then branch
  `refactor/standalone-ai-service`. Original branch/tag still resolve to the original SHA.
- Original integrated models, seeds, migrations, privacy-filtered saver, documents and
  transaction/restart/deletion tests remain in that reference. No application database
  was migrated by the refactor. See [classification and recovery](integrated-day8-reference.md).

## Implemented extraction

- Installable `mentoros-ai` package under `src/mentoros_ai`; old ORM package excluded.
- Retained original graph/typed state, diagnosis, strategy priorities, explicit answer
  routing, bounded Ollama provider, restricted parser/spawned evaluator, exact mastery
  arithmetic and all Day 8 authored patterns/confidence policy.
- Original ten Day 6 exercises and four Day 8 pattern examples retained as pure data.
  Canonical subject code remains `math`, matching the actual original curriculum.
- Added versioned bounded contracts, pure calculation/observation/event proposals,
  stateless TutoringAgentService and authenticated internal FastAPI routes.
- Replaced database context access with injected InMemoryContextLoader and typed
  HTTPBackendContextLoader. Both pass the same ownership/snapshot/exercise contracts.
  HTTP failures cannot select synthetic context. Total timeout and cancellation tested.
- Misconception contexts use verified scoped observations; confidence/count are derived
  from distinct exercise IDs. Synthetic demo accumulation changes teaching after two
  distinct errors. Explicit requests and prerequisite priorities remain intact.
- Removed database/session/progress/assignment CRUD, checkpoint persistence and
  PostgreSQL dependencies from runtime. No calculation claims storage success.
- Added independent install instructions, constraints, image recipe, database-free CI,
  OpenAPI/JSON examples and complete Java ownership/transaction handoff.

## Verification executed

Use `.venv/Scripts/python.exe` on this Windows workspace; the portable commands below
assume the environment is activated. A fresh Python 3.12 venv was created and installed
without ORM/PostgreSQL drivers. Generated legacy editable metadata was relocated into
an ignored local environment reference so it could not contaminate package discovery.
The wheel was then built and installed into that environment, replacing the editable
install. Runtime imports were verified to come from `site-packages`.

| Executed command/check | Actual result |
|---|---|
| `python -m pip install -e ".[dev]"` in fresh venv | Passed |
| `python -m pip wheel --no-deps --wheel-dir dist .` | Passed; standalone wheel built |
| `python -m pip install --force-reinstall --no-deps dist/mentoros_ai-0.2.0-py3-none-any.whl` | Passed |
| `python -m pip check` | Passed; no broken requirements |
| Import availability checks | No legacy mentoros, sqlalchemy, alembic, asyncpg or psycopg required/installed in wheel environment |
| `python -m pytest -q` from installed wheel | **293 passed, 0 failed, 0 skipped in 34.41s** |
| `python -m ruff check src tests scripts` | Passed |
| `python -m mypy src/mentoros_ai` | Passed; 46 source files |
| `python scripts/demo_ai.py` | Passed; real evaluation -> .400 tentative -> .600 confirmed -> worked_example; proposed score .180 |
| `python scripts/smoke_server.py` | Passed; real Uvicorn subprocess and loopback HTTP, health, tutoring, spawned SymPy, mastery, confirmation and generation 501 |
| `python scripts/export_contracts.py` | Passed; generated OpenAPI and synthetic request/response files |
| OpenAPI 3.1 specification validation (`openapi-spec-validator`) | Passed in the 28-case API suite |
| Original algorithm structural comparison | Parser, worker, evaluator, strategy, mastery, confidence and LLM function/class bodies preserved |
| `git diff --check` | Passed |
| `docker build -t mentoros-ai:refactor .` | Could not complete: Docker Hub auth endpoint connection timed out while fetching python:3.12-slim metadata |

The active suite consists of **210 retained original AI cases and 83 new boundary
cases**. The other **97** original integrated cases remain at the recovery tag; they
are not silently counted as standalone passes. New cases cover service authentication,
OpenAPI/security, inline/loaded context, request isolation, malformed/private inputs,
HTTP failures/deadlines, absent credentials, no fallback, production mock rejection,
real signature matching for both patterns, distinct evidence, capped confidence,
replay provenance, explicit priorities, fresh-process imports and transient continuity.

## Limits and readiness

- Docker build/runtime validation remains incomplete due to registry connectivity.
- No new remote CI result is claimed: this refactor is local and has not been pushed.
  CI is configured for Ubuntu/Python 3.12; verify its actual result after publication
  before merging. Successful local Windows tests do not establish a Linux CI result.
- Future Java endpoint behavior is verified with MockTransport, not a real Java service.
- Mock memory is explicitly synthetic and non-durable. Real continuity requires a
  resupplied authorized snapshot. No cross-service atomicity/idempotent commit is claimed.
- Only two authored error patterns; confidence is heuristic, not diagnosis/probability.
  Correct answers do not resolve/decay hypotheses. Distinct questions are not necessarily
  psychometrically independent. Parser notation is intentionally limited.
- Windows process grammar/timeouts are verified here; Unix CPU/address-space limits
  are preserved but Linux/container execution is pending remote/container verification.
- Day 9 generation is explicitly 501. Ollama infrastructure is retained/tested with
  fakes; no live generated teaching or production reliability claim is made.

The standalone foundation is ready to begin Day 9 with synthetic authorized context.
Day 9 has not been implemented. Read [Java handoff](backend-handoff.md),
[API contracts](api-contracts.md) and [revised roadmap](roadmap.md) first.
