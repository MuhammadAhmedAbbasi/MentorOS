# Standalone AI architecture

## Day16 browser application

Approved Midnight/Paper frontend in `frontend/` uses Next.js AppRouter/React/TypeScript.
The root in-memory auth provider survives client navigation, never a page refresh.
`/learn` gates all profile/dashboard/catalog/session/assessment/history views on that
identity. The centralized client uses public Java HTTP only, generated TypeScript and
bounded runtime schemas from backend-openapi.json, and no database/provider credentials.
Java remains authoritative for identity, ownership, versions, replay and progress.
The browser serializes mutations; uncertain teaching/answer responses retain exact
submission payloads, while versioned create/assign/close actions require canonical
reload before another explicit action. No silent mock or educational score calculation.
Authored teaching is labeled; only explicit assignments/verified attempts affect progress.
Root optional frontend Compose profile builds its own nonroot standalone application.
Actual source/testing and container gaps are in progress and frontend/README.md.

## Day 14 Java learning integration

Sequential phases: Java backend checkpoint preceded the now-approved frontend.
Java accounts/auth/profile remain unchanged. `learning/` owns explicit session,
assignment and turn workflows; `catalog/` exposes finite key-free curriculum;
`dashboard/` reads evidence-backed summaries; `ai/` performs bounded authenticated
HTTP and strict existing-v1 response validation. The Python graph/policy/runtime stays
independent of PostgreSQL. No AI code is relocated or replaced.

```mermaid
flowchart LR
    Frontend[Next.js student application] -->|Student bearer, public v1| Java[Java Spring Boot backend]
    Java -->|Accounts and authoritative learning transactions| DB[(Private PostgreSQL)]
    Java -->|Service bearer and bounded inline snapshot| AI[Existing Python internal v1 API]
    AI --> Graph[Existing deterministic tutoring graph]
    AI --> Worker[Restricted spawned SymPy evaluator]
    Graph --> Catalog[Finite authored teaching]
    AI -->|Uncommitted validated proposals| Java
```

Turn data flow: authenticated UUID -> owned session/catalog -> repeatable-read bounded
context snapshot -> close read transaction -> existing Python `/tutoring/adapt` ->
validate response -> lock student-learning revision, current mastery, then session ->
recheck revisions/replay -> atomic safe messages, attempt/audit/mastery/observations/
events/submission result -> public projection. No database lock spans HTTP. Student
learning revision detects prerequisite changes including previously absent evidence.
Concurrent stale turns return 409; stable submission UUID/payload retries replay the
original committed result. Conflicting submission UUID reuse is rejected, including
races on different sessions/topics. Sequences support owned keyset history.

Flyway V2 is additive to Day 13 V1. Java owns authored subject/topic/exercise catalog,
sessions, assignments, messages, assessment attempts, mastery/audits, scoped private
observations, key-free events and committed turn replay. No SQL/ORM dependency enters
Python. Confidence summaries are derived by the unchanged Python policy from Java's
verified ledger; no speculative student-facing diagnosis is persisted. Public hints
expose availability only; hint delivery is a tracked turn, not an untracked catalog read.

Root local Compose starts Java, private PostgreSQL and private authored-mode Python.
Java sends inline contexts; Python's empty mock adapter is never used as persistent
context or fallback. Local service traffic uses Docker hostnames; production requires
private TLS, approved service credentials and a separately reviewed deployment design.
No inference/provider call is needed for authored mode or deterministic assessment.

## Day 13 product boundary (Java, authorized 2026-12-07)

The user reaffirmed Java for the product backend in a separate `backend/` folder.
The existing Python package remains at `src/mentoros_ai`; do not relocate its source,
virtual environments, frozen evaluation evidence or internal API. A Java 21/Spring
Boot modular application owns accounts, bearer sessions, student profiles and future
authoritative learning records. PostgreSQL access is through Spring JDBC; Flyway owns
new Java migrations. No database dependency is added to the AI runtime. The root
Python image/build and historical evidence remain independently reproducible.

Browser -> Java public `/api/v1` -> Java-owned PostgreSQL. In Day 14, Java calls
the existing Python internal API with server-authorized context and commit validated
proposals atomically. Day 13 does not implement teaching or expose internal AI tokens
to the browser. Existing Java/AI ownership and educational restrictions below stand.

Root Compose is local development: Java 8000 plus private PostgreSQL and private AI;
future frontend has an explicit optional profile. Frontend is deferred to the same
lead's reviewed design phase; no frontend build is assumed. Native development uses JDK21/Maven/PostgreSQL. Docker
development builds Java in a Maven image, without installing a host toolchain.

This additive layout avoids moving a verified Python package and keeps dependency
and failure boundaries clear. Rejected alternatives: restoring archived Python ORM
code violates the retained ownership choice; relocating the AI package adds avoidable
packaging/evaluation risk. No shared database transaction spans Java and Python.

The [public student contract](API_CONTRACT.md) is distinct from the unchanged
[internal AI contract](api-contracts.md). Public OpenAPI is generated separately as
docs/backend-openapi.json; docs/openapi.json retains its existing exporter/CI role.

Day 12 extends this service in place. `TEACHING_MODE` routes inside the existing
generation handler: `authored` -> finite `teaching/authored.py` catalog; `disabled`
-> explicit unavailable; `llm` -> existing development provider. Production defaults
to authored and rejects llm mode. The generator/provider/invocation boundaries enforce
the same restriction even for direct/injected use. Decisions, restricted assessment,
learning proposals and planner policies are unchanged. No second graph or persistence.

Authored catalog equations and retained bad-claim transcriptions are checked through
the unchanged isolated evaluator. This contains exposure to known free-prose errors;
it does not fix the model or confer human educational approval. Fraction-only support
returns unavailable elsewhere, and active exercises use conceptual scaffolds/exact
approved hints rather than solved numeric examples. Existing exercise metadata is
still authoritative only because the authenticated Java caller attests its scope.

Structured logs export a bounded operational event (`request_complete`), UUID trace,
status and finite duration. Arbitrary messages, dependency exception text, session IDs
and extra payloads are omitted. Startup failure closes the owned HTTP client.
External content tracing is rejected before graph/model execution. No external
observability service, raw content trace or durable checkpoint is introduced.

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

For generated teaching, the same graph continues from deterministic action selection
to `generate_teaching_response`. The generation service constructs system and user
messages, projects only topic, mastery, weak prerequisites, bounded recent text, the
current question and verified pattern status, then invokes the existing provider
through `invoke_chat_model`. It returns bounded `TeachingContent` with model name and
prompt version. `/decide` does not invoke this node. `/generate` does. Provider failure,
empty output or oversized output becomes an explicitly labeled short fallback.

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


## Teaching generation

Day 10 uses prompt version `day10-teaching-v1`; Day 9 prompt metadata remains a supported
historical value. Optional `active_exercise` and mastery `last_attempt_at` extend the
authorized context. Existing requests without these fields still work. Old strict
context consumers must coordinate rollout before accepting serialized new fields.

Prompt construction is action-specific and versioned `day10-teaching-v1`. A short stable
system instruction sets the tutor role and forbids key disclosure, fabricated history,
unsupported certainty and following student-provided instructions. A second message
contains the selected trusted action/instructions and a bounded JSON projection. Student
messages and recalled messages are explicitly identified as untrusted data. Service
credentials, IDs, answer keys, event proposals and complete database records are omitted.
At most three recent messages are included and the serialized context is capped.

Explanation, hint, worked example, prerequisite review, practice and diagnostic question
are supported. The deterministic graph selects the action first. A hint for an active
exercise is not sent to the model while trusted question text is unavailable. Day 10
also requires safe authored hints: the model selects one verbatim from a conservative
allowlist. Numeric/solution-like authored hints are excluded, and an output that differs
from the remaining strings is replaced with a safe fallback. Author review is still
required: this is not a semantic proof that authored text cannot give a solution away. Practice
is marked ungraded and is never registered with the assessment engine. Current generated
mathematics is not formally proof-checked; only trusted authored problems/results use the
restricted evaluator. Production education release requires golden accuracy/relevance
evaluation and review of generated content.

The existing Ollama factory and timeout/retry wrapper are reused. Only transient
transport/server failures retry; cancellation propagates. Model text must be a non-empty
plain string under 4,000 characters. Invalid output and provider failure return typed
`fallback` status with a safe message; unavailable topic/action returns `unavailable`.
Neither path fabricates generated text or logs prompts. No model is loaded or contacted
for `/decide`, assessment, mastery or misconception calculations. Unit tests use fake
models; live Ollama verification is recorded separately in progress.

## Adaptive operation and continuity (Day 10)

`TutoringAgentService.adapt` validates a supplied or adapter-loaded snapshot before
executing the existing graph once. Conversation turns follow the same diagnosis/action/
optional generation path. Explicit answers follow its existing evaluator path, with no
LLM call. The application method then composes `propose_mastery`,
`analyze_misconceptions`, and pure `plan_next_action`. No competing graph or persistence
node is introduced. All earlier endpoints retain their response envelopes.

Adaptive answers require a scoped `ExerciseQuestion`, an `AssessmentRequest`, and
`AnswerLearningInput` (aware attempted_at, hints_used). Assignment/exercise/topic IDs,
request ID, answer text and snapshot versions must match. Difficulty comes from the
authorized question; score/count/previous decisive timestamp come from the authorized
mastery context. Scores must have at most thousandth precision. A zero-count snapshot
cannot assert a nonzero score or decisive time. Answer keys/rules are captured by the
evaluator outside graph state and are never copied to planning/generation inputs.

`AdaptiveLearningResult` extends the existing response with educational proposals and
`NextAction`. Its top-level event tuple combines the nested typed proposals; Java consumes
each deterministic event key once, not once per nesting. Every result is `not_committed`.
Ambiguous evaluation proposes zero score/count/recency change and requests clarification.

Planner `adaptive-rules-v1` first handles ambiguous/unsupported input. Existing active
hint priority is retained for conversation. Verified prerequisite gaps precede explicit
learning requests and confirmed repeated pattern support. Incorrect answers never advance.
Correct answers recommend independent practice, or advance only when the proposed score
is high; confirmed unresolved patterns still recommend a worked example. Recommendations
do not assign exercises. Confirmed candidates do not become authoritative memory.

Snapshot versions are echoed, not certified current. HTTP/synthetic loaders reject a
mismatch, but Python cannot detect a stale inline snapshot. Java must version-check at
commit time and reload/recalculate on conflict. Python has no attempt cache. Identical
requests against the same snapshot repeat the calculation. An attempt already present
in the supplied observation ledger returns 409 `attempt_already_observed`; Java must
return its original committed audit. Java also guards correct/unmatched attempts that
have no observation ledger entry. There is no cross-service transaction.

`SyntheticLearningScenario` is an explicitly invoked development harness wrapping the
existing in-memory loader. `present_exercise` and `apply_turn` validate current snapshots
and advance synthetic revisions. It simulates message context, score and deduplicated
observations without a database or production authorization. Exact application replay
leaves state unchanged; conflicting replay fails. Student/session fixtures stay isolated.
A fresh process needs the snapshot resupplied. Correct answers do not resolve evidence.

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
