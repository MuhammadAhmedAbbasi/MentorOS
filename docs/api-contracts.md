# Internal API contract v1

The executable schema is [openapi.json](openapi.json); regenerate with
`python scripts/export_contracts.py`. [examples/](examples) contains synthetic JSON
requests and responses for each implemented operation, including tentative and
confirmed misconception analysis. These fixtures contain **synthetic** keys only.

## Transport and trust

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
authoritative assessment. Current context carries an active exercise ID but no trusted
question text, so an exercise-specific hint returns a safe fallback without calling the
model. Assessment submissions stay on their explicit evaluation path and do not receive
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
