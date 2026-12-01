# Standalone AI architecture

This branch extracts the completed Day 8 intelligence, preserving the original Day 4
DAG and Days 6-8 algorithms. The source baseline is commit
`8d08703c3a6122cd916ec06bdeffa16ac7794e44`, recovered using the annotated tag
`archive/day8-integrated-8d08703`. No Java or frontend code is implemented here.

## Data flow

```mermaid
flowchart LR
    UI[Future student UI] --> Java[Future Java backend]
    Java --> DB[(Java-owned PostgreSQL)]
    Java -->|Authenticated snapshot and turn| AI[Python internal API]
    AI --> Graph[LangGraph diagnosis and strategy]
    AI --> Math[Restricted spawned SymPy worker]
    AI --> Learning[Mastery and misconception policies]
    Graph --> Result[Decisions and uncommitted proposals]
    Math --> Result
    Learning --> Result
    Result --> Java
    AI -->|Optional authorized context request| Java
```

For example, Java loads a student's fraction mastery and recent six messages, checks
session ownership, and sends that bounded snapshot to `/tutoring/decide`. Python
constructs fresh state, loads the injected snapshot through ContextLoader, diagnoses
mastery, and selects a teaching action. The response contains no invented tutor text.
Java saves the message and decision metadata if its transaction succeeds.

For an answer, Java verifies the assignment and supplies its authored reference key
to `/assessment/evaluate` or the explicit answer path in `/tutoring/decide`. Python
passes it directly to the bounded evaluator, outside graph state. A spawned process
compares exact rational or polynomial expressions and returns a key-free result.
Java submits the trusted result and current score to the pure mastery calculation,
then atomically stores the attempt, score, audit and event proposals.

If the incorrect answer matches an authored signature, Python suggests a possible
pattern. Java supplies verified observation metadata. Python validates scope,
detector version, topic catalog and attempt provenance, deduplicates exercise IDs,
and proposes confidence/confirmation. Java commits uniqueness and summaries. A later
authorized context can carry that ledger into teaching selection.

## Boundaries and adapters

`ContextLoader.load(ContextRequest) -> LearningContext` is retained. Graph nodes do
not import adapters, SQL, HTTP clients or LLM providers. Both loaders use the same
scope validator, checking student, session, subject, requested topic, active exercise
and requested snapshot version. Context evidence itself is revalidated at the boundary.

`InMemoryContextLoader` accepts injected validated fixtures and has no default student.
Its explicit `simulate_observation` method accumulates synthetic ledger entries only
for demos/tests. It has no disk persistence, cross-process consistency or production
authorization. Separate instances isolate tests; production configuration rejects it.

`HTTPBackendContextLoader` implements the future Java endpoint using an injected
httpx client and token provider. It has a total deadline, HTTP timeouts, bounded
response size, no redirects, typed parsing and matching ownership. Failures become
structured errors. There is no production-to-mock fallback or hidden retry.

An authenticated request may instead provide inline `LearningContext`. Java is the
trusted authority in both modes. Python cannot independently look up ownership in
Java's database; a service token grants access to trusted internal capabilities, not
authentication for a student browser. Java must never proxy browser-supplied keys or
unchecked context directly to Python.

## Graph continuity and privacy

Each request creates fresh `TutoringState` and executes the existing DAG. Question
and clarification intents follow load -> diagnose -> select action. Only explicit
answer intent follows evaluation; numeric question text remains a conversation turn.
Missing trusted assessment input yields an explicit unavailable outcome. Unknown
intent yields the existing fallback. An optional injected `update_memory` handler
can return typed event proposals after evaluation; it performs no persistence here.

No checkpointer is installed or passed to LangGraph. Current/recent message text is
transient process memory; reference expressions are excluded even from graph state.
Responses exclude raw input, context copies, keys and normalized reference expressions.
Logging records trace ID, response status and elapsed time, never request bodies or
provider exception text. Keep external content tracing disabled; enabling third-party
LangSmith tracing requires a separate explicit privacy/retention design.

Continuity across restarts requires the backend to resupply the current topic,
assignment, mastery, bounded messages and verified observations. Synthetic memory is
lost at restart by design. There is no cross-service atomic transaction. Python's
success means calculation completed; Java's successful commit establishes persistence.

A future durable AI checkpoint could contain only execution IDs and decision metadata,
with Java-managed ownership/deletion references, or Java could own that metadata itself.
Any such change needs explicit retention/deletion and restart tests. Do not restore
conversation channels or answer keys to durable snapshots.

## Runtime and security

FastAPI, Pydantic, LangGraph, LangChain/Ollama, SymPy and httpx remain. SQLAlchemy,
Alembic, asyncpg, psycopg and the PostgreSQL checkpoint saver are removed from runtime
and packaging. LangGraph's generic checkpoint dependency is transitive; no PostgreSQL
schema or saver is used. Tested dependency versions are recorded in
`requirements-tested.txt`; installation and CI use them as constraints. Upgrades
must rerun parser/worker, provider, graph, API and adapter contracts, regenerate
OpenAPI and inspect changes. Historical saver upgrades additionally need the archived
Alembic/schema compatibility tests if that integrated application is revived.

All internal routes and schema/document endpoints require a constant-time-checked
Bearer token, including development. `/health` exposes process health only. Input
bodies are limited to 256 KiB; individual strings, lists and numeric fields have
additional bounds and unknown fields are rejected. Validation and unexpected errors
are sanitized. Production requires real backend mode, independent strong secrets and
HTTPS backend calls. TLS for inbound traffic, secret distribution/rotation, service
allowlists and abuse/concurrency controls belong to the deployment boundary.

No application creates a student, opens a database transaction, writes messages or
claims successful score/event storage. The future Java transaction and conflict
protocol are detailed in [backend-handoff.md](backend-handoff.md).
