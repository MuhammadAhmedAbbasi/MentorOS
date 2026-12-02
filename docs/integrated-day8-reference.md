# Day 8 preservation and responsibility audit

Source branch: `feature/day8-learning-memory`.
Source commit: `8d08703c3a6122cd916ec06bdeffa16ac7794e44`.
Annotated recovery tag: `archive/day8-integrated-8d08703`.
Refactor branch: `refactor/standalone-ai-service`.

The source checkout was clean. Before extraction the full PostgreSQL-enabled suite
ran successfully: **307 passed, zero failures/skips in 133.06 seconds** with `CI=true`.
Ruff passed; the original mypy command passed across 49 source files. The tag was
created at that actual SHA before modifying code. Historical feature branches were
not changed. No existing database was migrated or deleted during extraction.

## Recover and inspect

```powershell
git show archive/day8-integrated-8d08703:src/mentoros/domains/memory/models.py
git show archive/day8-integrated-8d08703:src/mentoros/infrastructure/database/checkpoints.py
git worktree add --detach ../mentoros-day8-reference archive/day8-integrated-8d08703
```

The detached worktree contains all original source, documentation, seeds, migrations,
configuration, tests and CI. Its README describes the historical PostgreSQL setup.
It needs its own Python environment with original dependencies. Use disposable test
databases. Do not run historical migrations against an unrelated database.

The tag/refactor commit are local until explicitly published. Preserve/publish both
references when publishing this work; do not force-push or rewrite Day 8 history.

## AI source mapping

Paths below are relative to the original `src/mentoros/` and new `src/mentoros_ai/`.

| Original component | Extracted location and treatment |
|---|---|
| `domains/tutoring/graph/{state,nodes,routing,graph}.py` | `agent/`; same typed DAG/routing/diagnosis, no checkpointer, typed proposal handler replaces persisted update ID |
| `domains/tutoring/services/strategy.py` | `teaching/strategy.py`; existing rule priorities preserved |
| `domains/tutoring/schemas/decisions.py` | `contracts/decisions.py`; existing actions/intents/statuses |
| `domains/tutoring/services/context.py` | `contracts/context.py`; same loader protocol, additional bounded scope/version and ledger validation |
| `infrastructure/llm/{base,provider}.py` | `llm/`; existing factory, retries, timeout, cancellation and sanitization |
| `domains/assessment/{parser,worker,evaluator}.py` | `assessment/`; unchanged restricted math and spawned worker behavior, imports relocated |
| `domains/assessment/schemas.py` | `assessment/schemas.py` plus `contracts/assessment.py`; pure rules/evaluation/public view retained, CRUD-only schemas removed |
| `domains/assessment/data/error_patterns.py` | `assessment/authored_patterns.py`; all four authored examples/two patterns retained |
| `domains/assessment/data/mathematics.py` | `assessment/authored_exercises.py`; all ten Day 6 authored exercises retained as pure data |
| `domains/memory/mastery_policy.py` | `mastery/policy.py`; exact heuristic-v1 Decimal calculation preserved |
| `domains/memory/misconception_policy.py` | `misconceptions/policy.py`; exact authored-match-v1 thresholds/confidence preserved |
| `domains/memory/{learning,mastery}_schemas.py` | Educational fields retained in versioned contracts; DB audit/event IDs replaced with proposals |
| `core/logging.py` | `core/logging.py`; JSON infrastructure retained; API logs metadata only |

New `agent/service.py` replaces the AI execution portion of TutoringSessions. New
contracts/services represent uncommitted educational calculations, and adapters replace
PostgresContextLoader. IDs supplied by Java identify proposed evidence, never a
fabricated committed record. Synthetic accumulation is explicit and non-durable.

## Backend components preserved in the tag

Removed from the installable runtime, not from history: students and curriculum ORM/
CRUD/seeds, assessment assignments/attempt persistence/readers, session/message services,
mastery audits/progress readers, misconception/event persistence, engine/mixins, privacy
filtered transactional PostgreSQL saver, public session/progress/identity APIs, all
Alembic files and PostgreSQL compose/configuration. Original curriculum prerequisites,
seed data and transactional constraints remain recoverable for the Java engineer.

Dependency audit: SQLAlchemy, asyncpg, Alembic, psycopg and
`langgraph-checkpoint-postgres==3.2.1` belonged to those persistence concerns and are
removed. FastAPI/Pydantic, LangGraph, Ollama/LangChain, SymPy and httpx remain AI runtime
requirements. Existing LangGraph was already 1.2.24; the extraction narrows its supported
major range rather than rewriting orchestration around a different framework.

The old PostgreSQL checkpoint design correctly filtered student_message/context from
snapshots and pending writes. It remains intact in the recovery reference. The new
service strengthens separation by configuring no saver and storing no graph channels.
If reviving/upgrading the integrated saver, rerun archived migration round trips,
schema drift and library compatibility tests; Alembic owned that pinned library schema.

## Complete original test classification

| Original test file | Classification | Treatment |
|---|---|---|
| `test_assessment.py` | AI algorithm / process integration | All parser, equivalence, malicious input, timeout/crash/cancellation cases retained |
| `test_learning_patterns.py` | AI algorithm | All authored signature, confidence, invalid pattern and strategy-priority cases retained |
| `test_mastery_policy.py` | AI algorithm | All deterministic Decimal, weighting, recency, clamping and invalid-evidence cases retained |
| `test_llm.py` | AI infrastructure | All factory, bounded retry, timeout, cancellation and sanitization cases retained |
| `test_tutoring.py` | AI orchestration | All state/node/routing/strategy cases retained; active-exercise scope added; persistence handler assertion now typed proposals |
| `test_smoke.py` | API/config contracts, ORM bootstrap | Historical file retained in tag; standalone health/config/import/security/OpenAPI coverage replaced in `test_internal_api.py`, `test_adapters.py` and retained LLM tests |
| `test_database.py` | Backend database | Tag: models, seed and relational constraints for Java reference |
| `test_migrations.py` | Historical migrations | Tag: upgrades/downgrades, schema drift, saver/privacy compatibility |
| `test_sessions.py` | Cross-layer integration / API | Tag: sessions, messages, checkpoints, ownership, transactions and restart |
| `test_assessment_sessions.py` | Cross-layer integration / API | Tag: owned assignments, atomic assessment, replay and concurrent turns |
| `test_mastery.py` | Cross-layer integration / backend database / API | Tag: atomic score/audit, concurrency, idempotency, progress and restart |
| `test_learning_memory.py` | Cross-layer integration / backend database / API | Tag: ledger, confirmed context, events, rollback, isolation and deletion |
| `database_fixtures.py`, `session_fixtures.py`, old `conftest.py` | Historical DB infrastructure | Tag: disposable PostgreSQL and platform-specific psycopg loop setup; no DB plugins loaded in AI tests |
| `assessment_workers.py` | AI test support | Retained spawned slow/crashing worker targets |

**210 original AI cases remain active.** The other **97** baseline cases concern the
integrated API/database and remain executable at the tag; they are not described as
passing in the standalone suite. New boundary cases add scope/adapter/authentication,
privacy, contract/proposal/replay, restart reconstruction and synthetic multi-turn
coverage. See current actual counts in [progress.md](progress.md).

Original database tripwire monkeypatches in graph tests were replaced by an AST import
boundary check and a fresh environment with no ORM/PostgreSQL packages. This makes the
independence check real rather than requiring database dependencies merely to patch them.
The original integrated atomicity tests are preserved, not claimed to test Java/Python
transactions. Java must rebuild and pass their equivalents before integration release.
