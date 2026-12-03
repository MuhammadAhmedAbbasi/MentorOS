# Internal API contract v1

The executable schema is [openapi.json](openapi.json); regenerate with
`python scripts/export_contracts.py`. [examples/](examples) contains synthetic JSON
requests and responses for each implemented operation, including tentative and
confirmed misconception analysis. These fixtures contain **synthetic** keys only.

## Transport and trust

Day 12 keeps all existing request/response envelopes and `/internal/v1` routes.
`TeachingContent` adds enum values only: prompt version `day12-authored-v1`, and
fallback codes `authored_safe_content` / `generation_disabled`. Existing statuses,
fields and old enum values remain supported. Strict Java enum consumers must accept
these values before deploying Day 12; this is a coordinated additive rollout, not
an assertion that strict old consumers can accept new enum values unchanged. New
[authored](examples/tutoring-authored-response.json) and
[disabled](examples/tutoring-disabled-response.json) response examples use the same
[generation request](examples/tutoring-generation-request.json).

Authored mode returns `fallback` with explicit authored metadata; it does not signal
a provider outage and must not trigger automatic retries. Disabled mode returns
`unavailable` / `generation_disabled`. Java should render/handle these intentionally
and never interpret HTTP 200 or `generated` as verified mathematical correctness.

Use `Authorization: Bearer <SERVICE_TOKEN>` over private TLS. Requests may originate
only from an authorized backend service that has already verified the student,
session, assignment and evidence. This is not a public student API. All routes except
`GET /health`, including `/docs` and `/openapi.json`, require the token. Local startup
requires a token of at least 32 characters. Production also requires HTTP backend mode,
a distinct backend token of at least 32 characters and an HTTPS backend URL.

Each request has `contract_version: "1"` (default), an operation `request_id` UUID
and an opaque, bounded `snapshot_version`. Python echoes the operation ID and snapshot
version. An optional `X-Request-ID` UUID is a separate transport trace ID; the server
returns it in a response header and sanitized error body. An invalid/missing header
gets a fresh trace UUID. Do not put identity, keys or messages in trace headers.

Java supplies stable `submission_id` and `attempt_id` for retries, then checks its
storage uniqueness constraints. Calculation retries are safe; Python keeps no
idempotency cache and does not assert exactly-once writes. Event proposal keys are
deterministic (`attempt_evaluated:<attempt>`, `mastery_updated:<attempt>`, and
`misconception_observed:<student>:<code>:<exercise>`). Java verifies and namespaces
keys in its authoritative storage; a correlation ID is not an idempotency guarantee.

Request/response bodies are bounded to 256 KiB at the API/client boundary. Unknown
fields, invalid UUIDs, unsupported versions, non-finite scores, invalid timestamps and
out-of-range counts are rejected. Numeric counts/difficulty reject booleans and string
coercion. Decimal scores travel as JSON strings; use Java BigDecimal, not binary float.

## Operations

| Operation | Input and behavior | Output |
|---|---|---|
| `GET /health` | No external dependency probe | Process status and contract version |
| `POST /internal/v1/tutoring/decide` | Student/session/subject, message, explicit intent/action, topic/exercise, version, optional authorized inline context | Route, diagnostic signal, teaching decision, optional assessment, event proposals |
| `POST /internal/v1/assessment/evaluate` | Authorized IDs, trusted reference expression, bounded answer and authored rules | Student-safe `public_result`, internal pattern suggestions, evaluator/detector version, attempt-event proposal |
| `POST /internal/v1/mastery/calculate` | Trusted attempt, previous Decimal score/count, difficulty/hints, result, aware timestamps, snapshot version | Proposed score/delta/weights, count/recency after, exact policy version, audit-event proposal |
| `POST /internal/v1/misconceptions/analyze` | Verified ledger metadata and optional current trusted evaluated attempt | Candidate observations, per-pattern confidence/confirmation, optional worked-example recommendation, internal event proposals |
| `POST /internal/v1/tutoring/generate` | Same authorized tutoring request/context as `/decide` | Deterministic decision plus typed teaching content/status/model/prompt version |
| `POST /internal/v1/tutoring/adapt` | Tutoring fields plus answer learning metadata and optional generation flag | Existing response plus mastery/misconception proposals and next action |

`/decide` remains deterministic and decision-only. `/generate` runs the same graph with
a generation handler after `select_action`; it never lets the LLM choose the action. A
success returns `teaching_response` with `kind`, bounded `text`, `topic_code`,
`generation_status`, configured model and `prompt_version`. Status is `generated`,
`fallback` or `unavailable`; a non-success status includes a bounded `fallback_code`.
Generation fallback codes include provider failure, invalid output, missing context,
unsupported action and active exercise question unavailable.

`/generate` uses `LLM_PROVIDER`, `LLM_MODEL`, `OLLAMA_BASE_URL`, timeout and bounded
retry settings. It constructs an Ollama client without contacting the server at startup.
When the call fails, it returns short explicitly labeled fallback content. Cancellation
propagates. The entire generated response is limited to 4,000 characters.

Every calculation/decision response says `persistence: "not_committed"`. The answer
key is never returned. Only `public_result` is suitable for projecting into a student
assessment response after Java commits the attempt. `internal_evaluation`, candidate
observations and tentative hypotheses remain internal. Do not forward an entire
internal response to the frontend.

An answer turn can include `assessment_input`, a full trusted AssessmentRequest. Its
student, session, subject, topic, exercise, snapshot, operation request ID and answer
must match the turn. Topic ID must also match loaded context. The key is captured by
the evaluator handler, not inserted into graph state. Without trusted assessment input,
the answer path returns the existing missing-exercise/assessment-unavailable outcome.
Unknown intent selects unsupported fallback; numeric text never infers answer intent.

## Authorized context contract (future Java)

Python calls `POST /internal/v1/learning-context` at `BACKEND_BASE_URL` using an injected
`Bearer BACKEND_TOKEN`. See [context-request.json](examples/context-request.json)
and [learning-context.json](examples/learning-context.json). Java returns one
LearningContext with student/session/subject, required snapshot version, current topic,
optional active exercise, mastery/prerequisites, last six messages in order, and up to
three pattern groups. Each group contains verified observation metadata, not a
caller-supplied count/confidence. Python derives support from distinct exercise IDs.

Java must verify session ownership, topic membership, active assignment and observation
provenance before responding. Python then rejects mismatched student/session/subject,
requested topic, exercise or requested snapshot version. A stale version requires Java
to refresh/retry the operation; it must not be silently substituted. A context request
may omit a topic to ask for the session's current context. In-memory fixtures use exact
scope keys and require an explicit fixture for that topic selection.

HTTP context calls use a configurable total and per-operation timeout (default 3s,
maximum 15s), capped streaming responses, no redirects and no automatic retries. 401/403
become context denial; 404 becomes unavailable context; other statuses, timeouts or
invalid schemas become backend-unavailable. There is never a synthetic fallback.

## Learning semantics

Mastery uses unchanged `heuristic-v1`: correct +0.08, incorrect -0.04, ambiguous zero;
difficulty weights 0.75/1/1.25 for 1-3/4-7/8-10; hint weight `1/(1+hints)`; spaced
correct evidence after more than seven days gets 1.1. Decimal precision 28, half-up
rounding to .001, clamp to [0,1]. Ambiguous evidence neither increments attempts nor
advances the previous decisive timestamp. Zero attempts means unknown mastery.

Misconception detector is `authored-match-v1`. Supported catalogs are fraction
numerator/denominator addition (`fractions`) and partial distribution (`basic_algebra`),
under subject `math` (the original curriculum code). Signatures must be distinct incorrect expressions under
the same restricted grammar as assessment. Unsupported/unmatched answers do not invent
patterns. Observations validate catalog/topic, version, aware time and consistent
attempt/student provenance. Exact retries and same-exercise attempts do not increase
support. Counts 1/2/3/4+ yield confidence .400/.600/.800/.900; at least two independent
verified observations permit confirmation. A current trusted result can propose the
second observation; confirmation becomes authoritative only after Java commits it.
Correct later answers do not resolve or decay existing hypotheses.

Generation supports explanation, hint, worked example, prerequisite review, practice and
diagnostic question. A generated practice prompt is labeled ungraded and is never an
authoritative assessment. Context with only an active exercise ID returns a safe fallback
for exercise hints. Day 10 question context and approved author hints permit the model
to select a safe hint verbatim. Assessment submissions stay on their explicit evaluation path and do not receive
LLM answer feedback. The prompt omits reference expressions and marked misconception
patterns remain tentative. Generated calculations are not formally verified; do not use
LLM text as assessment evidence.

## Errors, deadlines and versioning

Errors have only `{"error":{"code":"invalid_request","request_id":"<transport UUID>"}}`.
They never include rejected input or exception text. Codes/statuses:

| Status | Codes |
|---|---|
| 401 | `service_unauthorized` |
| 403 | `context_mismatch` |
| 404 | `context_unavailable` |
| 409 | `attempt_already_observed` (adaptive operation only) |
| 413 | `request_too_large` |
| 422 | `invalid_request`, `invalid_evidence`, `assessment_configuration_invalid` |
| 500 | `internal_error` |
| 503 | `backend_unavailable`, `llm_invocation_failed` (generation normally returns a typed safe fallback) |

Evaluation returns bounded reason codes: equivalent, not_equivalent, unsupported_input,
timeout, resource_limit or worker_failure. Timeouts/crashes are ambiguous evidence,
not wrong answers. Default worker deadline is 5s, maximum 30s, including admission and
startup. Two evaluations are admitted per process; cancellation terminates/reaps the
worker. Bound Java's call budget (for example 10s with a 5s worker plus 3s context),
retry only eligible transient failures and never hold indefinite database locks.

Breaking field or behavior changes require `/internal/v2` and a new contract version.
Optional additive fields still require coordinated consumer deployment because schemas
forbid unknown fields. Policy versions are independent: do not change heuristic-v1
arithmetic under the same version. Regenerate examples/OpenAPI and run shared adapter,
worker, graph, API and Java consumer contracts on dependency or schema upgrades.

## Unified adaptive operation (Day 10)

See [adaptive answer request](examples/adaptive-answer-request.json),
[answer response](examples/adaptive-answer-response.json),
[hint request](examples/adaptive-hint-request.json), and
[hint response](examples/adaptive-hint-response.json).

`AdaptiveRequest` extends `TutoringRequest`: `answer_learning` is null for conversation,
or contains an aware `attempted_at` and strict bounded `hints_used` for explicit answers.
`generate_teaching` defaults to true; set false for deterministic conversation planning.
Answer turns always skip generation, independent of that flag. Numeric question text
still never implies answer intent. Answer intent requires complete trusted assessment
and learning metadata, rather than silently producing partial learning proposals.

Context may now supply `active_exercise`: exercise/assignment/topic IDs and topic code,
bounded question text, strict difficulty 1-10 and up to three `safe_hints`. It may not
contain reference expressions, grading signatures or private rubric fields. The exercise
and topic must match the context and assessment; assignment must match the assessment.
The enclosing authenticated snapshot attests student/session ownership. Java must verify
that ownership against its database. Question/hint data must be genuinely student-visible.

Mastery context adds optional aware `last_attempt_at` for the previous decisive evidence.
Omitting it means the trusted snapshot attests no known timestamp, so no recency bonus
is earned. For `/adapt` answers, a score finer than .001 is rejected, not rounded, and
zero evaluated attempts cannot assert a nonzero score/time. Difficulty comes from the
authorized question, and prior score/count/time come only from the authorized context.

`AdaptiveLearningResult` keeps the existing identity, decision, route, assessment and
event fields, then adds nullable teaching/mastery/misconception results and required
`next_action`. `NextAction` includes a deterministic reason, planner version, topic,
`basis` (`authorized_snapshot` or `proposed_learning`) and
`assignment_status: recommendation_only`. Candidate confirmation in a proposal cannot
appear as saved memory until Java verifies and commits it. Correct answers never erase
existing misconception evidence. Ambiguous answers keep score/count/time unchanged and
request clarification without labeling the answer wrong.

Java may use `/adapt` for the whole turn, or the earlier independent endpoints for
component operations. Do not score the same attempt again through both. Top-level
`event_proposals` aggregates the nested events; consume each key once. The current
graph answer decision remains `fallback/answer_evaluated`; `next_action` is the typed
educational recommendation after assessment, not an assessment error.

Known attempt IDs present in supplied observation metadata return 409 before evaluation
to prevent visible double scoring. There is no global replay store. Identical uncommitted
requests against the same snapshot are deterministic calculations, not persisted retries.
Java must catch all already-committed attempts, validate snapshot freshness and return
the original audit or recalculate on version conflict. An inline snapshot can be stale
despite matching request fields; Python makes no claim otherwise.

Hints use prompt `day10-teaching-v1`. Only exact backend-approved incremental text can
pass through for an active exercise. Numeric/solution-like hints are excluded before
prompting. Model output outside the remaining allowlist becomes `hint_safety_rejected`;
missing question keeps `active_exercise_context_missing`. No approved hint also falls
back without a model call. This conservative implementation restricts useful hints:
author review is required and prompt instructions alone are not a no-leakage guarantee.

Old requests omitting new context fields remain valid; `/decide` does not gain adaptive
response fields. Coordinate strict consumer upgrades for the optional context fields,
new generation prompt-version value and hint fallback code. Exported examples contain
synthetic keys only, never a live student's answer key.
