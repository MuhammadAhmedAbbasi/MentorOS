# Java backend integration handoff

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
