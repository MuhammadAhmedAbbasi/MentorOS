# MentorOS — Development Progress

## Current Status

**Day:** 8
**Task:** Complete
**Date:** 2026-12-01

---

## Day 1 — Requirements and Architecture Planning ✓

### Decisions Made

| # | Decision | Recorded in |
|---|---|---|
| 1 | Technology stack finalized | ADR-001 |
| 2 | LLM provider abstraction (Ollama now, Anthropic later via factory) | ADR-002 |
| 3 | Stub auth (UUID header) for v0.1 | requirements.md |
| 4 | 10 seeded mathematics topics | requirements.md |
| 5 | pgvector prepared in schema but unused in v0.1 | database-schema.md |
| 6 | LangGraph DAG per turn, no intra-turn cycles | ai-workflow.md |
| 7 | Mastery heuristic: delta formula with difficulty + recency weights | ai-workflow.md |
| 8 | Misconceptions confidence-gated (evidence_count ≥ 2 to surface) | database-schema.md |
| 9 | expected_answer never checkpointed, always fetched from DB | ai-workflow.md |
| 10 | API-only v0.1, no frontend | requirements.md |
| 11 | LLM model: qwen3.5:9b (Ollama); embeddings: qwen3-embedding:0.6b | ADR-001 |

### Files Created

- `docs/requirements.md`
- `docs/roadmap.md`
- `docs/architecture/system-overview.md`
- `docs/architecture/database-schema.md`
- `docs/architecture/ai-workflow.md`
- `docs/decisions/ADR-001-technology-stack.md`
- `docs/decisions/ADR-002-llm-provider-abstraction.md`
- `pyproject.toml`
- `.env.example`
- `.gitignore`

---

## Day 2 — Project Foundation ✓

### Verification Results

| Check | Result |
|---|---|
| `pip install -e ".[dev]"` | ✓ All dependencies installed |
| `ruff check src tests` | ✓ All checks passed (0 errors) |
| `pytest -q` | ✓ 6 passed, 0 warnings |
| `GET /api/v1/health` | ✓ `{"status":"ok","version":"0.1.0"}` |
| `docker-compose.yml` YAML | ✓ Valid |
| Git commit + push | ✓ a7cfe2c pushed to origin/main |

### Fixes Applied

- **Dockerfile**: Copy `pyproject.toml`, `README.md`, `src/` before `pip install`; runtime deps only (no `[dev]` in image)
- **CI**: Added `.github/workflows/ci.yml` — Python 3.12, pip install, ruff check, pytest on push/PR
- **logging.py**: Fixed timestamp to use `datetime.fromtimestamp(tz=UTC)` (proper microsecond UTC ISO-8601); added `reset_request_context()` function
- **main.py**: Request ID middleware validates + truncates header, resets context vars in `finally` block; import block sorted
- **tests/test_smoke.py**: Replaced `os.environ.setdefault` with `monkeypatch.setenv`; `autouse` fixture clears `get_settings` cache between tests; added `test_health_generates_request_id_when_absent`
- **README.md**: Full professional documentation — prerequisites, install, env config, Docker, running API, tests, project structure
- **pyproject.toml**: Added `asyncio_default_fixture_loop_scope = "function"` to silence pytest-asyncio warning

### Files Created/Modified

- `src/mentoros/__init__.py`
- `src/mentoros/main.py`
- `src/mentoros/core/config.py`
- `src/mentoros/core/logging.py`
- `src/mentoros/core/exceptions.py`
- `src/mentoros/api/routes/__init__.py`
- `src/mentoros/api/routes/health.py`
- `src/mentoros/domains/` (all `__init__.py` placeholders)
- `src/mentoros/infrastructure/` (all `__init__.py` placeholders)
- `tests/test_smoke.py`
- `tests/__init__.py`
- `tests/conftest.py`
- `Dockerfile`
- `docker-compose.yml`
- `.github/workflows/ci.yml`
- `README.md`
- `pyproject.toml`

---

## Day 3 — Database and Curriculum Foundation ✓

### Verification Results

| Check | Result |
|---|---|
| `docker compose ps` | ✓ `mentoros_db` healthy, pgvector 0.8.7 available |
| `alembic upgrade head` | ✓ 13 tables created |
| `alembic downgrade base` → `upgrade head` | ✓ Round-trips cleanly |
| `alembic check` | ✓ No drift between models and migration |
| `python scripts/seed_curriculum.py` (run twice) | ✓ 10 topics, 11 prerequisite edges, no duplicates |
| `pytest -q` | ✓ 15 passed (6 smoke, 9 database), 0 warnings |
| `ruff check src tests scripts migrations` | ✓ Clean |

### Decisions Made

| # | Decision | Reason |
|---|---|---|
| 1 | Docker Postgres on host port **5433** | A native PostgreSQL service (`postgresql-x64-19`) holds 5432 on this machine; connections to 5432 were reaching it, not Docker |
| 2 | Models live in each domain's `models.py`; `mentoros/models.py` is the registry | Keeps domain ownership; Alembic needs one import that sees every table |
| 3 | Engine created lazily (`get_engine()`), not at import | Importing the app never opens a connection; tests can set the URL first |
| 4 | `student_memories` (pgvector) deferred to its own v0.2 migration | An unused table is cost with no benefit; image already has pgvector |
| 5 | Added `learning_events.idempotency_key` (unique, nullable) | Requirement: idempotent learning events |
| 6 | CHECK constraints instead of PG ENUM types | Easier to evolve in migrations |
| 7 | Separate `mentoros_test` database; each test rolls back | Tests never touch dev data or each other |

### Files Created/Modified

- `src/mentoros/infrastructure/database/engine.py`, `mixins.py`
- `src/mentoros/domains/{students,curriculum,assessment,memory}/models.py`
- `src/mentoros/models.py`
- `src/mentoros/domains/curriculum/seed.py`, `data/mathematics.py`
- `scripts/seed_curriculum.py`
- `alembic.ini`, `migrations/env.py`, `migrations/versions/050886459566_initial_schema.py`
- `tests/test_database.py`
- `docker-compose.yml`, `.env.example`, `core/config.py` (port 5433)
- `main.py` (dispose engine on shutdown)
- `.github/workflows/ci.yml` (Postgres service, migrations, seed)
- `README.md`, `docs/architecture/database-schema.md`

### Outstanding Issues

- Docker CLI is not on the default PATH in new terminals; add `C:\Users\Administrator\AppData\Local\Programs\DockerDesktop\resources\bin` to the user PATH.
- Two native PostgreSQL services are installed (16 stopped, 19 running). They are not used by MentorOS and can be uninstalled.
- At the Day 3 handoff, CI was awaiting remote verification; the successful run
  was confirmed during Day 4 (see below).

---

## Day 4 — LangGraph Tutoring Foundation ✓

### Repository Audit

- Started from a clean `main` at `cd5b525707e0ebc33b449cf589f5691563b70820`.
- Working branch: `feature/day4-tutoring-foundation`.
- Used `mentorenv` (Python 3.12.8); the default shell Python is 3.10 and is unsuitable.
- Baseline: editable installation and Ruff passed; `pytest -q` reported **9 passed,
  9 skipped** while Docker PostgreSQL was stopped. Started the existing Compose
  database for subsequent integration verification.
- Confirmed the existing commit's GitHub workflow **completed successfully**:
  https://github.com/MuhammadAhmedAbbasi/MentorOS/actions/runs/45107690041
  This resolves the earlier Day 3 CI uncertainty. Day 4 results below describe local
  verification; check GitHub Actions for the published branch's remote CI result.

### Implemented

- Pydantic `TutoringState` with UUID identity, explicit intent/action enums, bounded
  input, typed context snapshots, diagnosis, route, and structured `Decision` output.
  Answer keys and assessment results are absent from execution state.
- Read-only async `ContextLoader` protocol with student/session/subject/topic scope
  checks. Per-turn outputs reset on load; partial node updates preserve input.
  The loader contract requires ownership authorization and active exercise validation;
  the synthetic development loader is not an authentication mechanism.
- A real compiled LangGraph DAG with conditional conversation, answer, and unknown
  intent paths. Numeric messages alone never imply answer submission. The graph
  ends after deterministic planning or an explicit unavailable/unsupported outcome.
- Evidence-based diagnosis: no evaluated attempts means unknown; thresholds are
  0.3 and 0.65. Prerequisite gaps require attempts and a score below 0.4.
- Deterministic action selection with explicit hint priority for an active exercise,
  prerequisite review, student requests, and safe fallback. High mastery defaults
  to practice; advancement requires an explicit request and sufficient evidence.
- Settings-driven `get_chat_model()` returns an Ollama `BaseChatModel` without
  contacting a server. Unsupported providers fail clearly. Settings validate model,
  HTTP(S) URL, timeout (1–300 seconds), and retries (0–5 additional attempts).
- `invoke_chat_model()` applies per-attempt async timeout and bounded backoff.
  Only transient connection/timeouts and HTTP 429/500/502/503/504 retry. Permanent
  failures stop immediately; cancellation propagates; no tools or writes execute.
- `scripts/inspect_tutoring_graph.py` supplies a synthetic, local invocation rather
  than a public stub endpoint. Updated README, environment example, and workflow
  design to describe the implemented scope and remove answer-key contradictions.
- Repaired the existing migration's downgrade ordering, preserving dependent FK
  removal before the session unique constraint. Added exercise-attempt ownership
  regression coverage and actual Alembic round-trip tests on fresh temporary databases.
- CI now type-checks tutoring and LLM modules in addition to lint and the full suite.

### Final Verification

| Check | Observed result |
|---|---|
| `pip install -e ".[dev]"` using `mentorenv` | Passed |
| `CI=true pytest -q` | **102 passed, 0 failed, 0 skipped** |
| Tutoring and mocked LLM tests | 81 tests; no database or Ollama required |
| Existing smoke and curriculum/database tests, including new ownership regression | 19 passed |
| Disposable PostgreSQL migration tests | 2 passed |
| `ruff check src tests scripts migrations` | Passed |
| `mypy src/mentoros/domains/tutoring src/mentoros/infrastructure/llm` | Passed, 15 source files |
| Explicit FastAPI startup → health request → shutdown | HTTP 200; `{"status":"ok","version":"0.1.0"}` |
| `python scripts/inspect_tutoring_graph.py` | Conversation → unknown → diagnose; `decision_only` |
| Migration `head → previous → head → base → head`, with `alembic check` | Passed; no schema drift |
| Rollback with duplicate topic codes across subjects | Expected uniqueness failure; upgraded schema preserved atomically |
| `git diff --check` | Passed |

Migration tests create uniquely named `mentoros_migration_*` databases and remove
them afterward; they do not downgrade development or pre-existing test databases.
The test role needs database creation permission. Database connection failures
fail in CI and may skip locally; none were skipped in the final run.

### Day 4 Scope at Completion

- No unresolved local verification blockers. Remote CI for the published commit
  must be checked separately. Actual Ollama inference has not been exercised; provider
  construction, timeout, retry, error, and cancellation behavior use fake models.
- There is no database-backed context loader, real session authorization, public
  tutoring API, checkpointer, assessment evaluator, memory writer, mastery updater,
  or generated tutoring response in Day 4. Decisions do not imply these occurred.
- Reverting to globally unique topic codes can fail once subjects share a code;
  conflicting data must be resolved before rollback. No automated data deletion
  or renaming was introduced.
- Day 5 added sessions, PostgreSQL-backed recent context, message persistence, and
  PostgreSQL checkpointing scoped by student and session while preserving the
  absence of answer keys from checkpoints and existing ownership constraints.
- Assessment, mastery updates, misconception persistence, and generated responses
  remain assigned to their later roadmap milestones.

---

## Day 5 — Sessions and Short-Term Memory ✓

### Implemented

- `SessionService` creates and resumes sessions by student ownership and subject;
  development students are provisioned idempotently. Unknown and foreign session
  IDs return the same not-found response. Closed sessions reject new messages.
- `PostgresContextLoader` implements Day 4's unchanged `ContextLoader` contract.
  It verifies session and subject ownership, reads the latest six ordered messages,
  topic mastery and attempts, direct prerequisite evidence, and up to three scoped
  misconception hypotheses. Missing or zero-attempt mastery remains unknown.
  An active exercise is rejected until assignment ownership exists in Day 6.
- Added a session API: create, resume, and send a tutoring turn. The student UUID
  header is accepted only when `APP_ENV=development`; no unauthenticated production
  identity was introduced. Client-supplied graph state, roles, or checkpoint thread
  IDs are rejected. Turns still return decision metadata; they do not fabricate an
  assistant response or assessment.
- Student messages use a database-generated monotonic sequence; the last six are
  retrieved in insertion order. Calls lock the owned session row, serializing turns
  and preventing checkpoint races.
- Integrated LangGraph `AsyncPostgresSaver` on the same physical PostgreSQL
  connection and transaction as message writes. The canonical thread ID is generated
  server-side from the owned student/session pair. Failed turns roll back new message
  and checkpoint writes together. Savepoint-mode saver operations work with SQLAlchemy.
- The PostgreSQL saver library is pinned to 3.2.1. Its schema revisions 0–9 are
  frozen in Alembic under `mentoros_checkpoints`; requests do not run DDL. Checkpoint
  thread ownership has cascading foreign keys, so student/session deletion removes
  their checkpoint blobs, writes, and snapshots.
- Checkpoint serialization disables pickle and restricts typed object deserialization
  to approved context and decision schemas. Student messages, recent-message text,
  answer keys, and full histories are not checkpointed. A follow-up privacy migration
  clears transient text written by the original Day 5 saver. Each request begins with
  fresh turn fields and restores only topic and active exercise identifiers.
- Added a Windows API launcher and pytest selector-loop factory for psycopg async.
  Updated setup/API documentation and CI type-check coverage.

### Verification

| Check | Result |
|---|---|
| `CI=true pytest -q` | **126 passed, 0 failed, 0 skipped** |
| Session/database/checkpoint integration | 21 passed; includes concurrent turns, API requests, rollback, ownership, and a new Python process |
| Alembic/checkpointer schema checks | 5 passed; includes existing-message sequence upgrade, legacy text redaction, and saver version synchronization |
| Ruff | Passed |
| mypy on session, memory, curriculum, identity, API, checkpoint, and Day 4 modules | Passed, 28 source files |
| Day 4 synthetic graph script | Passed; graph and deterministic decision nodes remain intact |

Tests use uniquely named disposable databases and never downgrade the development
database or mutate the pre-existing test database. The migration fixture requires
the PostgreSQL test role to have `CREATEDB` permission.

### Remaining Scope

- The UUID request header is only a development identity stub; use real authentication
  before exposing session APIs outside a trusted local environment.
- The workflow persists student messages and decisions, but response generation and
  assistant-message production are still Day 9 work. Assessment and mastery writes
  also remain deferred; the session layer never claims they occurred.
- The checkpoint migration freezes the supported library schema. Upgrade the pinned
  package and Alembic migration together, and check compatibility before changing it.
- Day 6 should add exercise assignment ownership, restricted math parsing/evaluation,
  and the answer workflow without ever placing answer keys in graph state/checkpoints.

### Day 5 Privacy Follow-up

Review found that the original Day 5 saver wrote `student_message` into checkpoint
JSON and recent message content into the serialized `context` channel. The original
progress wording claiming student input was not checkpointed was inaccurate. The
saver now replaces both transient channels with `None` before checkpoint writes and
omits them from pending writes. Topic identifiers and structured decisions remain
checkpointed; recent conversation text is loaded fresh from `messages` each turn.
  Alembic revision `a8fd20c79c3b` removes legacy transient channel blobs and pending
  writes and redacts JSON checkpoint fields. Automated disposable-database tests
  verify current writes contain no conversation text, legacy content is scrubbed, and
  authoritative `messages` remain available. Session continuity is preserved across
  requests and fresh processes. This correction supersedes the earlier Day 5
  checkpoint-retention wording above.

---

## Day 6 — Mathematics Assessment Engine

### Implemented

- Continued from clean Day 5 privacy fix `a3db6c1` on
  `feature/day6-assessment`. Baseline: 126 passed, zero skips. No Day 4/5 redesign.
- Added a strict arithmetic tokenizer/parser with exact rational numbers, decimals,
  fractions, polynomials in x/y/z, implicit multiplication, Unicode operator
  normalization, bounded integer powers, and configured numeric assignments (`x=3`).
  No untrusted input reaches Python eval, SymPy sympify, or parse_expr.
- Grammar bounds: 256 characters, 80 tokens, 12 parenthesis levels, degree 12,
  exponent magnitude 8, 12 digits per numeric token, and 4096-bit rational components.
  Functions, general equations, sets, symbolic denominators, scientific notation,
  percentage notation, and LaTeX return ambiguous rather than guessed results.
- Added a spawned worker evaluator. A shared application evaluator admits at most
  two workers, bounds admission/startup/evaluation by `SYMPY_TIMEOUT_SECONDS` (1–30,
  default 5), and terminates/reaps workers on timeout or cancellation. Unix workers
  additionally enforce CPU/address-space limits. Windows uses grammar limits and
  process termination; no OS-level Windows memory ceiling is claimed.
- Added PostgreSQL exercise assignments with composite student/session ownership
  and a partial unique index permitting one active assignment per session. Attempts
  reference the exact owned assignment and exercise via a composite FK. Migration
  `b6e72490d102` preserves legacy attempts with nullable new metadata.
- Added public exercise assignment and answer endpoints. The server picks an
  authored question by topic and nearest difficulty; clients cannot supply keys,
  results, graph state, or arbitrary exercise IDs. Answer records return only
  attempt/assignment/submission IDs, result, and a bounded reason code.
- A new `evaluate_answer` graph node is injected through a handler. Existing
  conversation nodes stay unchanged, and graph users without an evaluator retain
  the explicit unavailable branch. Numeric conversation text remains a question;
  clients must use the answer endpoint with a stable submission UUID.
- Attempts, student-answer messages, assignment completion, and checkpoints commit
  atomically under the existing session row lock. Exact payload retries return the
  same attempt; changed-payload UUID reuse is rejected. Concurrent retries evaluate
  once. Correct/incorrect results complete assignments; ambiguous results keep them
  available for revision. Replay does not create another message or checkpoint.
- Private answer keys remain inside the assessment service/worker. Submitted text
  and recent context retain Day 5 checkpoint redaction. Only public result metadata
  reaches graph state. No mastery, learning-event, or misconception writes were added.
- Added ten authored math exercises, one per existing topic, and an idempotent seed
  script that never overwrites an installed reference key. Public question messages
  are persisted when first assigned; no fabricated tutoring feedback is generated.
- Shared existing disposable database/API fixtures across session and assessment
  tests without removing regression cases. CI now seeds exercises and type-checks
  assessment modules too. README, workflow, schema, and environment notes are updated.

### Verification and Limitations

| Final check | Observed result |
|---|---|
| `CI=true pytest -q` | **217 passed, 0 failed, 0 skipped**, 69.76 seconds |
| Restricted parser and isolated evaluation tests | 73 passed; includes 20 real-process correctness cases |
| Assessment/session integration tests | 17 passed; includes real API dependencies and fresh-process assessment |
| Existing tests plus new graph-handler path | All pass; rollback/concurrency/privacy regressions retained |
| Ruff (`src tests scripts migrations`) | Passed |
| mypy (assessment, tutoring, memory, service, API, and infrastructure modules) | Passed; 38 source files |
| Editable package installation | Passed |
| Real API startup, health, assignment, answer, shutdown | Passed on disposable PostgreSQL |
| Alembic round trips, model drift, saver schema compatibility, legacy text redaction | Passed |
| Day 4 synthetic graph script | Passed |

- Restricted grammar tests and real spawned-process evaluation cover correct,
  incorrect, ambiguous, malicious, excessive, and undefined inputs; actual slow
  worker termination, cancellation cleanup, and worker crashes are exercised.
- PostgreSQL tests cover real API dependencies, assignment continuity across a fresh
  process, ownership rejection, conflicting submission IDs, concurrent replay,
  rollback after evaluation, malformed server rules/reference answers, and absence
  of raw answers/reference keys in all checkpoint storage tables.
- Exact equivalence is supported; tolerances, roots, answer sets, general equation
  solving, and required written-form checking remain outside this milestone.
- No live Ollama inference is needed for deterministic assessment. Generated teaching
  feedback remains Day 9 and auditable mastery updates remain Day 7 work.
- New migrations have been tested only on disposable databases. Run
  `alembic upgrade head`, then the curriculum and exercise seed scripts to enable the
  new endpoints against a local development database. The results above describe
  local verification; check GitHub Actions for the published branch's remote CI result.

---

## Day 7 — Mastery Scoring and Learning Progress

### Repository Audit and Scope

- Started from clean Day 6 commit `614392d` on `feature/day7-mastery`.
- Baseline: `CI=true pytest -q` reported **217 passed, 0 skipped**.
- The existing score/audit tables were present but disconnected from assessment.
  Day 7 extends the graph and services without replacing the Day 4–6 architecture.

### Implemented

- `mastery_policy.py` implements immutable policy `heuristic-v1` using Decimal,
  explicit input timestamps, three-decimal ROUND_HALF_UP, and [0,1] clamping.
  Correct/incorrect base deltas are +0.08/−0.04. Difficulty weights are 0.75 for
  levels 1–3, 1.0 for 4–7, and 1.25 for 8–10. Hints multiply by 1/(1+hints_used).
  Correct evidence after a gap strictly greater than seven days gets a 1.1 recency
  bonus; incorrect evidence never receives a larger penalty because of elapsed time.
- `AttemptReader` loads only owned persisted correctness evidence, topic, difficulty,
  hint count, and timestamp. Student messages and answer keys are never inputs to
  scoring and are absent from policy snapshots.
- `MasteryService` initializes a student/topic row, locks it, and checks the unique
  attempt audit again before calculating. Different sessions for the same topic
  therefore cannot overwrite one another's progress. Audit student ownership is
  enforced by a new compound database FK as well as scoped service reads.
- A new optional graph `update_memory` handler runs after `evaluate_answer` and
  records `mastery_update_id`. Checkpoints store only this audit reference; current
  long-term scores are freshly read from PostgreSQL. Conversation turns cannot
  change mastery, even if the student claims to understand the topic.
- Every processed attempt creates one append-only service audit entry with policy
  version, exact weights, source timestamps, before/after evidence counts, and
  previous/new scores. Ambiguous attempts get a zero-change audit but do not add
  decisive attempts or change recency. Initialized zero with zero attempts remains
  unknown; public progress returns null rather than implying low understanding.
- Score changes, audit entries, assessment records, assignment completion, messages,
  and checkpoints share the existing transaction. Failure after scoring rolls all
  new records back. Duplicate/concurrent submissions return the original attempt
  and original mastery change, even when later answers have increased the score.
- Answer responses now include `mastery`; historical Day 6 replays with no audit
  return null and are not retrospectively scored. Legacy audit rows keep their
  original score values and are labeled `legacy` with absent detailed evidence.
- Added development-only student/subject/topic progress and history GET endpoints.
  History is ordered by an audit sequence and limited to 50 entries per page with
  a cursor. Student deletion cascades into scores, audits, and attempts.
- Migration `c7a91d582e40` adds audit version/snapshot/sequence fields, range/count
  checks, and audit attempt ownership. Existing migration round-trip and schema
  compatibility checks remain in the suite. README, schema/workflow docs, and CI
  type-check coverage describe the implemented behavior.

### Final Verification

| Check | Observed result |
|---|---|
| `CI=true pytest -q` | **273 passed, 0 failed, 0 skipped**, 92.46 seconds |
| Pure scoring tests | 38 passed; difficulty/hint/recency boundaries, rounding, clamps, invalid evidence |
| Mastery integration tests | 16 passed; concurrency, exact retry, rollback, isolation, pagination, deletion, and legacy replay |
| Graph/migration checks | Passed; answer → memory node ordering, schema round trips/drift, legacy audit preservation |
| Real API lifecycle and fresh-process progress | Passed; created/evaluated answer yields persisted 0.080 score and one audit |
| Ruff (`src tests scripts migrations`) | Passed |
| mypy (domain services, graph, API, infrastructure) | Passed; 43 source files |
| `pip install -e ".[dev]"` | Passed |
| Day 4 synthetic graph invocation | Passed |
| `git diff --check` | Passed |

### Remaining Limitations and Day 8 Handoff

- The score is an initial transparent heuristic, not a calibrated probability of
  competence. Repeated authored questions can still earn credit; broader independent
  question coverage and later tracing/evaluation work are needed.
- Hints are scored only from persisted server evidence. No generated hint delivery
  exists yet, so normal Day 6/7 attempts currently record zero hints.
- No bulk historical scoring, event-log writes, misconception updates, or generated
  teaching feedback were added. Day 8 should add confidence-gated misconception
  persistence and structured learning events without weakening atomicity/privacy.
- The API still accepts UUID headers only in development and is not production
  authentication. No student input or reference key was added to checkpoints/audits.
- Migration verification uses disposable PostgreSQL databases; the local development
  database was not automatically migrated. A future migration downgrade removes new
  audit metadata, so rollback on a populated database requires deliberate review.
- The results above describe local verification. Check GitHub Actions for the
  published Day 7 branch's remote CI result.

---

## Day 8 — Misconception Tracking and Structured Learning Memory

### Audit and Implementation

- Started from clean Day 7 commit `e15e971` on `feature/day8-learning-memory`.
  Baseline full suite: **273 passed, zero skips**. Existing summary/event models had
  no per-attempt misconception provenance or application event writer.
- Added bounded, authored incorrect-answer signature matching inside the existing
  isolated SymPy worker. Configuration allows at most three distinct catalog codes
  and expressions per exercise. The evaluator validates patterns against the same
  restricted grammar and rejects signatures equal to the correct answer or to one
  another. It emits suggestions only for evaluated incorrect answers.
- Chose deterministic authored matching for this milestone; general LLM-assisted
  detection is deliberately deferred. This gives reproducible evidence and keeps CI
  independent of Ollama. A wrong answer matching a pattern is a hypothesis about
  behavior, not proof of the mental cause of the error.
- Added four exercises and two catalog patterns: fraction numerator/denominator
  addition and partial distribution. `seed_learning_patterns.py` installs them
  idempotently without overwriting reference keys. Selection now prefers unseen
  exercises before nearest difficulty, supporting independent observations.
- Attempts persist internal matched codes and detector version `authored-match-v1`;
  the public answer record excludes suggestions. Pattern expressions/answer keys
  never enter graph state, checkpoints, events, or observation records.
- Added `misconception_observations` with compound owned attempt/exercise and
  topic/catalog foreign keys. A unique student/catalog/exercise key allows one
  support item per distinct question; a unique attempt/catalog key protects replay.
- The existing graph memory handler records misconception observations/summaries
  after mastery under the same student/topic lock and transaction. Observation and
  event failure therefore rolls back attempts, scores, audit, messages, assignment
  completion, and checkpoints. Replays and concurrent submissions remain idempotent.
- Confidence policy: one distinct question = 0.400 (internal); two = 0.600;
  three = 0.800; four or more capped at 0.900. Confirmation requires at least two
  verified observations and matching summary support, not summary fields alone.
- The context reader now loads only confirmed patterns, fixing the old path that
  included single observations. Confirmed evidence can select a worked example;
  explicit requests, active-exercise hints, prerequisite review, and unknown-state
  diagnosis keep priority. No generated teaching text is fabricated.
- Added typed append-only event writes for evaluated attempts, mastery updates,
  and internal misconception observations. Idempotency keys derive from evidence IDs.
  Payloads have bounded IDs/result/score/version metadata without raw answer text,
  reference expressions, prompts, or conversation history copies.
- Added paginated confirmed-memory and assessment/mastery-event GET endpoints,
  scoped to the current development identity. Unconfirmed observations never appear
  on student-facing feeds. Page size is limited to 50; context loads at most three
  confirmed patterns. Production mode rejects the existing UUID identity stub.
- Migration `d8c124b73052` adds provenance and catalog consistency, and changes
  learning-event ownership to a compound session FK with cascading deletion. Legacy
  summaries are retained but not confirmed without evidence. Invalid legacy
  topic/ownership rows block migration rather than being silently rewritten.
- Student deletion removes observations, summaries, events, and attempts. Session
  deletion removes its events and attempt-linked support. A stale summary is hidden
  after support deletion until a new observation recomputes the aggregate.

### Verification

| Final check | Observed result |
|---|---|
| `CI=true pytest -q` | **307 passed, 0 failed, 0 skipped**, 137.56 seconds |
| New authored detection/policy tests | 16 passed |
| New learning-memory PostgreSQL/API tests | 18 passed |
| Ruff (`src tests scripts migrations`) | Passed |
| mypy (domain services, graph, API, infrastructure) | Passed; 49 source files |
| `pip install -e ".[dev]"` | Passed |
| Migration round trips/schema drift and saver compatibility | Passed |
| Actual API startup → two evaluated pattern errors → confirmed memory → teaching selection → shutdown | Passed |
| Fresh Python process retrieves confirmed memory and adapts teaching | Passed |
| Day 4 synthetic graph and `git diff --check` | Passed |

- Tests retain Day 5–7 transaction, replay, restart, evaluation-timeout, and mastery
  regressions. New cases cover real two-question detection, no-confidence inflation,
  concurrent independent support, rollback, context gating, fresh-process teaching
  adaptation, deletion, catalog scope, events and API privacy.

### Known Limits and Day 9 Handoff

- Only two authored patterns/four examples are supported. Unmatched incorrect
  answers remain unknown; no universal misconception detector is claimed.
- Confidence values are explicit heuristics, not calibrated probabilities. Distinct
  exercise IDs avoid trivial repeats but do not guarantee psychometric independence.
- Later correct answers do not automatically resolve a misconception or decay its
  confidence. This needs an explicit evidence-backed resolution policy later.
- Events are append-only by service convention; no DB immutability trigger is added.
  Only new processed attempts produce events; legacy attempts are not backfilled.
- New DDL is verified on disposable databases. Development databases require
  `alembic upgrade head` plus the existing seed scripts and the new pattern seed.
- Day 9 can consume confirmed scoped context for LLM-generated teaching. Preserve
  the answer-key/checkpoint boundary and never present hypotheses as established
  diagnoses. The results above describe local verification; check GitHub Actions
  for the published Day 8 branch's remote CI result.

---

## Upcoming

See [roadmap.md](roadmap.md) for the full 12-day plan.

