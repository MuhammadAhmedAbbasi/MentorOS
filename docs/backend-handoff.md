# Java backend integration handoff

## Day16 frontend continuation

The founder approved Midnight/Paper. The real `/learn` student application now consumes
this unchanged Java contract for auth, profile, dashboard, sessions, authored teaching,
assessment, progress and paginated history. See frontend/README.md and current progress
for actual browser results and the open frontend container gate. Earlier frontend-deferred
statements below describe the completed backend phase, not current application status.

## Day 14 complete backend checkpoint

Java 21/Spring Boot backend/ now implements the student API described in
[API_CONTRACT.md](API_CONTRACT.md) and generated
[backend-openapi.json](backend-openapi.json). Internal Python OpenAPI below remains
separate/unchanged. Frontend Next.js/TypeScript work is sequential and deferred until
this backend checkpoint is reviewed with the separate advanced design prompt.

System: browser bearer -> Java ownership/validation -> PostgreSQL bounded context ->
existing authenticated Python adaptive API -> strict response validation -> Java
version/replay checks and atomic commit -> student-safe response. Java owns all
accounts, session state, messages, assignments, attempts, mastery/audits, observation
ledgers and events. Python stores no history, answers, checkpoints or product records.
Inline context avoids implementing the optional Python->Java context callback.

Use auth/register/login to obtain opaque 24h bearer, then auth/me/profile endpoints.
Browse mathematics/three topics/six authored exercises; create a topic session; send
conversation with submission UUID/version. To assess, explicitly assign a same-topic
authored exercise, then submit its answer through the assessment route. Java supplies
authoritative reference/rules, server time and tracked hint count; Python restricted
SymPy decides correctness. Only decisive verified attempts affect heuristic-v1 counts/
scores; ambiguous attempts preserve score/count/recency. No explanation/view/practice
recommendation is evidence of mastery. Dashboard shows actual stored records, explicit
empty states and null recommendation. Fractions has finite authored teaching; other
supported catalog topics offer assessment and explicit unavailable teaching.

Database relationships: app_user -> auth_session/profile/learning_revision/mastery;
subject -> topic -> authored exercise; student -> teaching_session -> assignments/
messages; assignment -> attempt -> mastery_audit/private observations/key-free events;
student submissionUUID -> one committed public response. Composite FKs bind attempt
student/session/assignment/exercise. Unique active assignment, unique attempt per
assignment, unique student/submission and distinct-exercise observation constraints
prevent duplicate evidence. Flyway V1 foundation and additive V2 learning migration
apply/validate at startup; no destructive reset or historical Python ORM is restored.

Preparation uses repeatable-read snapshots. No lock spans AI HTTP. Commit locks student
learning revision, mastery, session, then validates versions; revisions detect all
assessment changes including prerequisites. Session assignment/hints/history changes
are guarded by its version. Submission replay is checked before HTTP and again at
commit. Duplicate same payload returns original result; conflicting reuse or stale
context returns409; reload and use new submission for a new calculation. Triggered
post-AI database failure rolls back all records; Python never claims durable success.

Frontend requirements: source/render semantics, schemas/nullability, pagination,
status codes, error codes and loading/retry protocol are in public contract. Send
bearer only to Java, retain unsent input, serialize workspace turns, use exact same
submission/payload on lost-response retry, fetch latest session after conflict.
Do not display internal pattern hypotheses, answer keys, hidden prompts or raw JSON.
Hints are requested through tracked messages; public catalog exposes availability.
Source metadata distinguishes authored/fallback/unavailable; no free-form LLM release
is implied. Recommended next actions remain recommendations, not graded assignments.

Local startup: configure random DATABASE_PASSWORD and SERVICE_TOKEN in untracked root
.env, then `docker compose up --build -d db ai backend`. Java localhost8000, optional
future frontend3000, database and AI no host binding. Compose is development-only;
production TLS/service allowlists, secret rotation, migration/runtime DB roles,
backup/restore, distributed abuse/concurrency controls and privacy retention/deletion
remain separate deployment work. No public production or regulatory claim.
Database statement/lock timeouts, whole-request/slow-client ingress deadlines and
capacity/load SLOs are not established by these local functional checks. Account/
session deletion APIs and retention jobs remain future work; no hidden AI storage
or checkpoint exists to substitute for that lifecycle design.

Verification: run `python backend/scripts/verify.py` (Docker/JDK21/Maven/PostgreSQL/
Python authored service) plus root source-bound AI gates. `--export` intentionally
regenerates public OpenAPI; default checks schema drift. Exact observed counts,
failures/repairs and unavailable checks belong in current progress; tests/code
generation alone are not a completed cross-service or educational acceptance claim.
Then run `python backend/scripts/validate_public_contract.py` in the existing Python
development environment to validate nine actual captured synthetic response shapes
and nullable request examples against the generated schemas. Output samples are
ignored backend/target artifacts, never learner data or tokens. CI installs the pinned
existing OpenAPI validator for this test-only check; no AI runtime dependency is added.
No frozen evaluation result or default model changed. Human educational review gates
remain open; Days 15-16 browser/UI/E2E are not performed by Day 14 backend verification.

Observed Day 14 results (2026-12-07): **444 Python tests and 40 Java tests passed**, zero
Java failures/errors/skips; final real-service Docker/Maven/Compose verifier passed
in 181.48s with restart 3.91s. Verified ownership, committed replay, concurrent conflicts,
forced post-AI rollback/retry, hint/evidence provenance, ambiguous no-score behavior,
V1->V2 preservation and AI/database outage handling. Nine actual public response
instances and nullable request examples validate against the exported schemas; final
no-export run found no drift. Ruff, mypy 75 files, dependency checks, root demos/HTTP/
internal exporter, handoff links and diff checks passed. Two independent review rounds
completed with confirmed findings fixed/rechecked. Host-native Java, frontend browser
journey, live inference, remote CI and production deployment were not performed.

## Day 12 operational handoff and deployment runbook

This is an internal Python integration artifact, not a deployed Java service or an
educational-release approval. The original transaction/version/storage rules below
remain authoritative. The fresh Day 11 qwen2.5:3b report, preliminary AI-assisted
scores, and qwen3.5:9b single smoke observation remain distinct. None supplies completed
independent human ratings. Do not automatically substitute model identifiers.

### Configure and launch

1. Build/test the exact source revision with constrained dependencies, wheel smoke,
   Docker smoke and CI. Record the resulting image ID/digest; promote that immutable
   artifact rather than rebuilding with unreviewed dependencies. Dockerfile pins the
   resolved Python 3.12 slim digest; change it only with deliberate verification.
   Record the final image digest per build. Package-index/build-tool availability
   remains an external build dependency even with constraints and a pinned base.
2. Provision two different strong credentials via the operator's secret manager:
   inbound `SERVICE_TOKEN` and outbound `BACKEND_TOKEN` (at least 32 nonblank characters;
   length checks do not prove entropy). Never put values in source, image layers or
   command history. Runtime env injection is supported; rotate/restart or roll replicas
   under an operator-controlled overlapping-credential procedure. Python currently
   accepts a single configured inbound token, so zero-downtime overlap belongs at the
   gateway/deployment boundary, not an invented dual-token feature.
3. Set `APP_ENV=production`, `BACKEND_MODE=http`, an HTTPS `BACKEND_BASE_URL`,
   `TEACHING_MODE=authored` (limited catalog) or `disabled`, and tracing flags false.
   Production rejects free-form llm mode; there is no automatic fallback to a model.
   Default `LLM_MODEL=qwen2.5:3b` is unchanged but unused in these production modes.
   Unsupported authored topics are unavailable, not silently routed to unverified LLM.
4. Example local image launch with secrets already injected into the shell environment:

   ```powershell
   docker run --rm --name mentoros-ai-internal -p 127.0.0.1:8000:8000 -e SERVICE_TOKEN -e BACKEND_TOKEN -e APP_ENV=production -e BACKEND_MODE=http -e BACKEND_BASE_URL -e TEACHING_MODE=authored mentoros-ai:<reviewed-tag>
   ```

   This command is a runbook example, not an executed production deployment. The Java
   URL must already be set. Use private service networking/TLS and ingress allowlists
   in real deployment; do not bind this internal API to a public student browser.
5. `/health` and the Docker HEALTHCHECK prove process liveness only. A healthy process
   can still have an unavailable Java backend or unsupported teaching topic. Validate
   configured service routing with a synthetic authenticated canary request, not real
   student content or an LLM inference probe. Inline authorized context avoids a
   backend lookup; it does not establish current Java snapshot versions.

### Request/failure protocol

Use generated [OpenAPI](openapi.json) and [examples](examples) for Java DTO/consumer
tests. JSON Decimal values remain strings/BigDecimal; IDs are UUIDs, attempted times
are timezone-aware, intent and contract/policy versions are explicit. Sample calls
are existing tutoring/assessment/mastery/misconception/adaptive request-response pairs.
Additional authored/disabled responses reuse the tutoring-generation request; consumers
must coordinate the new prompt/fallback enum values before rollout.

| Result | Java client action |
|---|---|
| 200 + not_committed | Validate IDs/snapshot/policy versions and envelope. Commit under the transaction/version rules below; never claim Python persisted data. |
| Teaching fallback authored_safe_content | Expected authored support, not a provider outage; show under the approved educational policy, do not retry for LLM output. |
| Teaching unavailable generation_disabled/unsupported_action | Deliberate release/capability restriction. Offer supported deterministic workflow or teacher escalation; no model/provider substitution. |
| 401/403/404 | Fix service credential or authoritative scope/context; no blind retry or identity guessing. |
| 409 attempt_already_observed | Load original authoritative audit/idempotency result; do not score again. |
| 413/422 | Correct bounded request/evidence; do not repeatedly submit the unchanged payload. |
| 503/backend transport timeout | Bounded transient retry only with stable submission identity and refreshed state where needed; Java owns replay/version guards. |
| Sanitized 500 or malformed/truncated JSON | Reject result, retain trace ID only, mark uncommitted, inspect operational logs; do not consume partial learning proposals. |

Timeout configuration is explicit: backend total deadline defaults 3s (max15s), SymPy
defaults 5s (max30s), process cleanup may need additional time. Development-only LLM
defaults 60s per attempt with two retries; it can consume about 181s including backoff,
so it must not inherit a 10s assessment client budget or be exposed as production-ready.
Authored/disabled production modes make zero model calls. Configure Java/gateway
deadlines above the selected Python operation's worst-case dependency budgets plus
cleanup; do not hold database locks while awaiting Python. The gateway must impose
finite header/body-read, total request and admission/concurrency limits; a 256KiB body
cap alone does not bound a slow sender or global load. Capacity SLOs remain unmeasured.

### Observe, recover and roll back

Application JSON logs expose request UUID, status, finite duration and redacted generic
runtime events; they omit arbitrary messages/exceptions/extras, request bodies, keys,
credentials and student/session IDs. Monitor error/fallback rates and duration using
those safe fields. Unknown event redaction trades detailed dependency diagnosis for
privacy; use synthetic reproductions and metadata, not enabling content tracing.
No external tracing/metrics vendor is configured or approved. All three LangChain/
LangSmith tracing flags must remain false; startup/graph/provider guards fail closed.

Container Uvicorn graceful shutdown is 5s; use `docker stop --time 10` and allow up to
15s in orchestration for cancellation/cleanup. The automated image probe holds an
authenticated partial request open while stopping. Existing worker timeout/cancellation
tests independently check spawned-process cleanup. This is local container evidence,
not a production failover/load test. The HTTP client closes on normal and failed startup.

On contract/config/privacy failure, drain internal traffic, disable teaching if needed,
stop the affected replica, restore the previous immutable image/config and rerun
liveness plus authenticated synthetic checks before resuming. Older enum consumers
must be coordinated as well as the image. Python has no schema migration, student DB,
checkpoint or rollback of learning records; Java must reconcile any authoritative
transactions separately. Rollback instructions are documented; no production rollback
or deployment is performed by this milestone. Learner-facing educational release
remains blocked pending qualified review and separate authorization.

Build the Java Spring Boot backend later against [OpenAPI v1](openapi.json) and the
[JSON examples](examples). Python's role is educational calculation and tutoring
orchestration. Java owns authorization, authoritative records and successful commits.
There is no Java implementation or distributed database transaction in this branch.

## Entities and integrity

| Entity | Backend responsibilities and invariants |
|---|---|
| Student | Account identity; all reads/writes scoped to the authorized student |
| Subject | Canonical curriculum codes; existing mathematics code is `math` |
| Topic | Subject-scoped unique topic codes and difficulty |
| Topic prerequisite | Subject consistency, no self links/cycles |
| Misconception catalog | Stable IDs/codes; topic membership; supported detector version |
| Exercise | Authored question/reference expression, difficulty and bounded rules; keys private |
| Exercise assignment | Owned student/session/subject/topic/exercise; one active assignment per session |
| Exercise attempt | Stable submission/attempt IDs, assignment ownership, trusted result and internal matched codes |
| Tutoring session | Owned student and subject; start/resume/close with closed-session checks |
| Message | Session/student ownership; bounded retrieval; durable insertion sequence |
| Student topic mastery | Current Decimal score, decisive count/time and optimistic version |
| Mastery audit | One update per attempt; exact policy/evidence/weights, previous and new score |
| Misconception observation | Owned attempt/exercise/topic/catalog; unique student/catalog/exercise and attempt/catalog |
| Student misconception summary | Derived support/confidence, first/last seen; never trusted without consistent live ledger |
| Learning event | Owned session/student, transactional proposal consumption, sequence and unique idempotency key |

The recovery tag contains the exact original models, seven migrations, foreign keys,
partial indexes, rollback tests, concurrency tests and deletion behavior. Start with
[the preservation guide](integrated-day8-reference.md), not an invented replacement
schema. These are references for Java's implementation, not dependencies of Python.

## Authentication and context

Authenticate the end user in Java. Verify student/session ownership before any AI call.
Resolve topic and assignment from trusted server records. An arbitrary browser UUID,
context or reference expression is not authorization. Never forward browser-provided
answer keys, matched pattern codes, evidence counts or current scores as trusted facts.

Use independent service credentials for Java-to-Python and Python-to-Java, private TLS and
service allowlists. Inject backend authentication through HTTPBackendContextLoader's
token provider; implement rotation in your secrets infrastructure. Do not send tokens
or keys in URLs. Production mock mode is rejected by Python.

Implement `POST /internal/v1/learning-context` using the request in
[context-request.json](examples/context-request.json), returning
[learning-context.json](examples/learning-context.json). Scope every query by the
authorized student, owned session and subject. Verify requested topic/exercise and
snapshot version, retrieve at most six recent messages in durable order, and include
at most three supported pattern groups backed by verified observations. Ownership
mismatch is 403, missing context 404, stale snapshot must be refreshed explicitly.
Python does not silently use a different version or synthetic replacement.

Alternatively Java can push that context inline to `/internal/v1/tutoring/decide`.
Use the same authorization and snapshot rules. Full context is supplied again after
Python restarts. Current topic and active assignment belong to Java's session state.
A Python process has no durable session or conversation history.

## Authorized operations

| Contract | Synthetic request | Synthetic response |
|---|---|---|
| Tutoring decision | [tutoring-request](examples/tutoring-request.json) | [tutoring-response](examples/tutoring-response.json) |
| Assessment | [assessment-request](examples/assessment-request.json) | [assessment-response](examples/assessment-response.json) |
| Mastery calculation | [mastery-request](examples/mastery-request.json) | [mastery-response](examples/mastery-response.json) |
| First pattern observation | [misconceptions-1-request](examples/misconceptions-1-request.json) | [misconceptions-1-response](examples/misconceptions-1-response.json) |
| Second distinct observation | [misconceptions-2-request](examples/misconceptions-2-request.json) | [misconceptions-2-response](examples/misconceptions-2-response.json) |
| Generated teaching | `/internal/v1/tutoring/generate` | Deterministic decision plus generated/fallback teaching content; still uncommitted |

For example, Python receives incorrect fraction answer `2/5` for a trusted synthetic
exercise whose answer is `5/6`. It returns `incorrect` plus an internal signature code.
Java stores that attempt and first observation. One verified observation remains a
0.400 tentative hypothesis. A different exercise matching the same pattern permits
0.600 confirmation after Java commits its second observation. The next authorized
context allows Python to select a worked example. Explicit requests and prerequisite
needs retain their original priorities.

For text generation, use `/decide` when only an action is needed and `/generate` when
student-facing teaching text is needed. The selected deterministic action is fixed before
the LLM call. Generation can return a labeled fallback; Java must not present that as
model-written. For exercise-specific hints, supply Day 10's scoped `active_exercise`
question and reviewed safe incremental author hints. Without them the service falls
back. Generated practice is ungraded and must not create an assignment.
Java should display only the typed `teaching_response.text` and action it has authorized,
not internal event proposals or misconception observations. Generated math has no formal
proof check in this milestone.

The wrong answer is evidence of a response pattern; it is not proof of a child's
mental cause, a clinical diagnosis or a calibrated probability. Correct answers do
not yet resolve or decay hypotheses. Distinct exercise IDs avoid trivial repeats but
do not guarantee psychometric independence. Do not invent a resolution policy in Java.

## Transaction and concurrency protocol

Day 10 adds `/internal/v1/tutoring/adapt` to orchestrate the same existing operations.
Use it for a full teaching/answer turn; use `/decide` for decision only, `/generate` for
teaching only, and individual assessment/mastery/misconception endpoints for separately
coordinated calculations. Do not apply the same attempt through both full-turn and
component paths. See [adaptive JSON](examples/adaptive-answer-request.json) and its
[response](examples/adaptive-answer-response.json).

For `/adapt`, supply the authorized question/assignment/topic IDs and difficulty, the
reference transiently under `assessment_input`, and `answer_learning` timestamps/hints.
Supply previous score/count/time under context mastery (`last_attempt_at` is the previous
decisive timestamp). New `safe_hints` must be reviewed student-visible incremental steps,
not disguised answer keys or full solutions. The hint model may select one verbatim.
Validate/update your strict consumers to accept the optional question/time context and
`day10-teaching-v1` prompt metadata. Existing request envelopes remain supported.

The unified result has `mastery_proposal`, `misconception_analysis` and `next_action`.
The latter is `recommendation_only`, never an assignment. Its `proposed_learning` basis
means Java must commit the supporting evidence before issuing the recommended teaching
turn from a fresh context. Aggregate event proposals repeat nested typed event metadata;
consume a key once. An ambiguous attempt requires no decisive mastery/count/time change.
Previously confirmed patterns remain after a correct response until a resolution policy
exists. Tentative hypotheses/candidate observations are internal and not browser feeds.

If the supplied ledger already contains the attempt, `/adapt` returns 409
`attempt_already_observed`. Return the original committed result from your attempt/audit
records. This check covers only visible observation metadata: correct/unmatched answers
and observations outside the bounded context require Java's own idempotency guards.
Never regard the echoed snapshot version as proof of current state. Inline context can
be stale; enforce optimistic versioning at commit and reload/recalculate on conflict.

1. Verify ownership and stable submission identity. A repeated submission with
   different content must conflict; an identical committed submission returns its
   existing authoritative result, without rescoring or adding observations.
2. Read a consistent snapshot: assignment version, topic mastery version/score/count,
   previous decisive timestamp and verified misconception ledger. Allocate or recover
   the same attempt ID. Do not hold an indefinite database lock across HTTP.
3. Call the bounded Python evaluation and calculation operations. Use explicit aware
   timestamps and BigDecimal strings. Verify request/attempt IDs, contract, evaluator,
   detector and mastery policy versions in returned proposals. Python's
   `persistence: "not_committed"` is intentional.
4. Begin a short authoritative transaction. Revalidate assignment/session status and
   optimistic versions; enforce one submission/attempt/update. If any snapshot changed,
   roll back, reload and recalculate with a bounded retry policy. A topic lock or compare
   and swap must serialize updates across sessions for the same student/topic.
5. Atomically commit attempt, assignment completion (decisive results only), message,
   mastery current value/audit, unique misconception observations, consistent summary,
   and learning events. Ambiguous attempts get no decisive count/recency increase.
   Only this successful transaction establishes persistence.
6. Return the committed student-safe projection. Do not send internal hypotheses or
   answer-key material to the frontend. An AI success followed by Java rollback must
   be reported as uncommitted/failed, not successful storage.

Use unique constraints as the final race/replay guard. Recompute summaries from actual
ledger entries; never increment confidence on every retry. Python's proposed current
observation must be committed before its confirmation appears in student context.
Deleting support must recompute or hide stale summaries. Existing confirmed-query
behavior requires summary count to equal the live verified ledger count.

Recommended call budgets are finite (e.g. 10s for a 5s worker and 3s context call).
Use bounded backoff only for retryable transport/503 failures. Do not retry validation,
ownership denial or conflicting payloads unchanged. On version conflict reload the
latest snapshot and recalculate. Configure gateway request/concurrency limits rather
than holding unlimited open transactions while waiting for Python.

## Storage, privacy and lifecycle

Java owns event IDs, sequence numbers, timestamps, idempotency, append-only convention
and feeds. Validate typed proposal metadata before consuming it. Use the original
student/catalog/exercise and attempt/catalog uniqueness boundaries, not just Python's
suggested strings. Persist attempt/mastery/observation events in the same transaction
as their evidence. Keep tentative observation events off student-facing feeds.

Never duplicate answer keys, raw answers, full histories or prompts into learning-event
payloads. Store authorized student messages/attempt answers only under the explicit
backend retention policy. Python does not log bodies or checkpoint any conversation.
Keep external tracing disabled until privacy/retention/deletion rules exist.

Implement student-data deletion, session deletion, cascades and removal/recomputation
of affected evidence. Provide bounded, student-scoped keyset pagination for history,
events and confirmed memory, with deterministic ordering and no tentative leaks.

## Contract release and acceptance

URLs carry major version `/internal/v1`; bodies default to `contract_version: "1"`.
Policy versions are independent. Breaking changes require v2 and coordinated consumers.
Strict unknown-field rejection means additive changes need consumer rollout too.
Use generated OpenAPI and examples in Java consumer tests; regenerate Python artifacts
on schema changes and inspect diffs.

Backend acceptance tests must restore the archived rollback, replay, concurrent-turn,
concurrent-mastery, fresh-process context, cross-student isolation and deletion cases.
Also test Java rollback after successful Python calculation, stale versions/conflict
retries, missing Python, malformed responses and duplicate evidence races. Python's
mock HTTP tests do not prove that an unbuilt Java implementation meets these rules.
