# MentorOS v0.1 — AI Tutoring Workflow

## Overview

A single LangGraph workflow executes a bounded DAG per tutoring turn. The compiled
graph can be reused; per-turn state is supplied on invocation. PostgreSQL remains
authoritative for learning history. Session checkpointing uses the canonical UUID
pair `(student_id, session_id)` and was added in Day 5.

## Implemented on Day 4

```text
START → load_context → route_intent (conditional edge)
                         ├─ question / clarification → diagnose_state → select_action → END
                         ├─ answer → assessment_unavailable → END
                         └─ unknown → unsupported_intent → END
```

`build_tutoring_graph(loader)` takes a read-only `ContextLoader`. Its request includes
student/session IDs, subject, requested topic, and active exercise ID. The loader
must authorize ownership and scope retrieval; the node additionally rejects returned
student/session/subject/topic mismatches. IDs alone do not authorize access. Day 4
ships controlled test loaders and an explicitly synthetic development loader; a
database-backed loader and session authorization are later work.

The result contains a `Decision` with `action`, `reason`, and `status`. Conversation
turns return `decision_only`; answer turns return `assessment_unavailable` or
`missing_active_exercise`; unknown intents return `unsupported_intent`. No response
generation, exercise evaluation, memory writes, mastery changes, or checkpointing
occur. `load_context` clears previous per-turn decisions and diagnosis before routing.

Run `python scripts/inspect_tutoring_graph.py` for a synthetic decision without
PostgreSQL or Ollama. No public tutoring endpoint is exposed at this milestone.

## Implemented on Day 6

The existing DAG now supports an injected `answer_handler`, routing an explicit
answer intent to `evaluate_answer`. Standalone Day 4 callers without that dependency
retain the explicit unavailable outcome. Session callers submit answers through
`POST /sessions/{id}/answer`; numeric conversation text still never implies answer
submission. Conversation nodes and Day 5 transaction/checkpoint ownership remain intact.

The session application verifies session ownership, an active exercise assignment,
and subject/topic membership. The assessment service privately loads the reference
answer; the graph sees only an attempt ID, assignment/submission IDs, result, and
reason enum. It never receives the answer key or a normalized reference expression.
`student_message` and `context` are still redacted by the checkpoint saver.

An authored-exercise assignment endpoint chooses an exercise by topic and nearest
difficulty. It persists the public question as an assistant message. Assignments
are authoritative PostgreSQL records, not client claims or arbitrary checkpoint IDs.
Only one active assignment per session is permitted. Correct/incorrect submissions
complete it; ambiguous submissions permit a revised answer. A stable submission UUID
and exact payload replay prevent duplicate attempts, including concurrent retries.

The evaluator tokenizes a finite arithmetic grammar and constructs SymPy values
using explicit operators. It never passes untrusted expressions to Python `eval`,
`sympify`, or `parse_expr`. Inputs are bounded to 256 characters and 80 tokens;
parenthesis depth is at most 12, polynomial degree at most 12, numeric tokens at most
12 digits, and integer powers between -8 and 8 (negative powers only for numeric
bases). Numeric arithmetic is limited to 4096-bit rational components. Division by
symbolic expressions is unsupported, avoiding hidden domain restrictions.

Exact rational/polynomial equivalence runs in a spawned process with a bounded
admission/startup/evaluation deadline. Timeout/crash yields an ambiguous result;
cancellation terminates/reaps the worker and rolls back the turn. Unix also applies
CPU and address-space limits; Windows uses process termination and grammar bounds.
No worker performs database writes, LLM calls, or generated code execution. Invalid
reference grammar/rules are configuration errors, not incorrect student attempts.

Day 6 does not generate teaching feedback, update mastery, or infer misconceptions.
The 10 seeded exercises require the existing curriculum seed and do not overwrite
existing reference answers when re-run.

## Implemented on Day 7

The session answer graph now runs `load_context → evaluate_answer → update_memory → END`.
An injected memory handler reads the owned persisted attempt through `AttemptReader`,
which returns only topic, result, difficulty, hints, and timestamp. It never loads raw
answers or reference keys. The graph's new `mastery_update_id` is only an audit
reference; PostgreSQL learning records remain authoritative. Conversation paths
perform no scoring, and missing evaluator/memory dependencies preserve the smaller
standalone graph used by earlier tests.

`heuristic-v1` is a deterministic initial policy, not a calibrated probability:

```text
raw_delta = base_delta * difficulty_weight * hint_weight * recency_weight
new_score = ROUND_HALF_UP(clamp(previous_score + raw_delta, 0, 1), 0.001)
applied_delta = new_score - previous_score
```

| Input | Weight/rule |
|---|---|
| Correct / incorrect / ambiguous | base_delta = +0.08 / −0.04 / 0 |
| Difficulty 1–3 / 4–7 / 8–10 | 0.75 / 1.0 / 1.25 |
| Hints used | 1 / (1 + hints_used); only server-recorded hints count |
| Correct attempt more than 7 days after the previous decisive attempt | recency_weight = 1.1 |
| All other recency cases, including no prior evidence | recency_weight = 1.0 |

Arithmetic uses a local 28-digit Decimal context and one final score rounding.
Only correct/incorrect outcomes increment `attempts_count` and update `last_attempt_at`.
Ambiguous attempts receive a zero-change audit entry but cannot turn an unknown
student into a low-mastery student or reset the recency clock. A placeholder score
row may be initialized to 0 with zero attempts for locking; public progress returns
`mastery_score: null` until decisive evidence exists. Out-of-order attempt timestamps
do not move `last_attempt_at` backward. No gap amplifies an incorrect-answer penalty.

`MasteryService` initializes the student/topic row with an upsert, locks that row,
and checks the unique attempt audit again after acquiring the lock. This prevents
lost updates across multiple sessions and duplicate application of the same attempt.
The existing transaction covers the attempt, score, audit, answer message, assignment
completion, and checkpoints. A later message/checkpoint failure rolls everything back.
Transport retries return the original audit change instead of recalculating against
newer mastery. A new FK enforces that audit student ownership matches its attempt.

Every new audit row contains previous/new scores, its policy version, exact weights,
source timestamps, difficulty, hints, and before/after evidence counts. The service
only appends audit rows. A generated sequence provides stable history pagination for
new writes. Older rows remain `legacy` with absent detailed evidence; migrations do
not invent data or apply mastery retrospectively to Day 6 submissions. Raw answers,
answer keys, and conversation text never enter mastery audit snapshots.

The development-only progress API reads current state and at most 50 audit entries
per page, scoped to the current student, subject, and topic. Subsequent tutoring
turns load the updated score through the existing context interface. Generated
feedback, misconception persistence, and calibrated tracing remain later milestones.

## Implemented on Day 8

The existing answer path remains `load_context → evaluate_answer → update_memory → END`.
`evaluate_answer` can now match up to three topic-catalog error patterns, configured
only in server-owned exercise rules. Matching occurs in the same resource-bounded
parser/worker as correctness evaluation. The reference and pattern expressions never
enter graph state, checkpoints, API responses, events, or misconception observations.
Correct and ambiguous results cannot carry detector suggestions. Invalid signatures,
patterns equivalent to the correct answer, or indistinguishable wrong signatures
are exercise configuration errors. No LLM call or generated authoritative diagnosis
is used for the initial implementation.

The assessment record persists only internal catalog codes and detector version
`authored-match-v1`; the public `AssessmentRecord` intentionally excludes those
codes. The `update_memory` handler applies mastery, then records learning memory
within the existing student/topic lock and transaction. `misconception_observations`
references an owned attempt and exact exercise. Its unique constraint allows one
support item per student/catalog/exercise, so retries and repeated questions cannot
inflate support. Two distinct exercise matches are required for confirmation.

| Distinct supported exercises | Policy confidence | Student/teaching visibility |
|---|---|---|
| 1 | 0.400 | Internal hypothesis only |
| 2 | 0.600 | Confirmed pattern |
| 3 | 0.800 | Confirmed pattern |
| 4+ | 0.900 maximum | Confirmed pattern; never certainty |

Confirmed retrieval requires both confidence ≥0.600 and at least two matching
observations from distinct exercises; summary counts must agree with the ledger.
Legacy summaries without provenance are not promoted. Context loads at most three
confirmed patterns. Teaching defaults to a worked example after explicit requests,
hint handling, prerequisite review, and unknown-state diagnosis; no low-confidence
hypothesis changes a teaching action. The catalog describes matched response patterns,
not a proven psychological explanation for a student's error.

`learning_events` now receives typed `attempt_evaluated`, `mastery_updated`, and
internal `misconception_observed` entries. Keys derived from owned attempt/observation
IDs make writes idempotent. Payloads contain bounded identifiers, result/score metadata,
and policy/detector versions. No raw answer, answer key, wrong-answer signature,
prompt, or conversation copy is included. The public event feed excludes observation
events; the misconception API returns only confirmed entries. Both APIs are bounded
and use the existing development identity dependency.

Events and support rows cascade with their student/session/attempt. Deleting support
may leave an old summary; it is suppressed until a subsequent new observation
recomputes the aggregate. No evidence is fabricated during migration, no legacy
attempt is automatically reprocessed, and no automatic resolution/decay policy is
claimed. Current limitations are two authored patterns, four supporting questions,
and heuristic confidence. General detection and richer teaching remain later work.

## Full v0.1 target

The graph distinguishes two entry paths:
- **Conversation turn**: student sends a message.
- **Answer submission**: student submits an answer to an exercise.

Both paths share the same state and traverse overlapping nodes; they diverge at the `route_intent` conditional edge.

---

## Typed Graph State

```python
class TutoringState(BaseModel):
    # Identity
    student_id: UUID
    session_id: UUID
    subject_code: str

    # Input
    student_message: str
    intent: Intent = Intent.QUESTION
    requested_action: TeachingAction | None = None
    current_topic_code: str | None = None
    active_exercise_id: UUID | None = None

    # Diagnosis and planning
    context: LearningContext | None = None
    route: Route | None = None
    diagnostic_signal: DiagnosticSignal | None = None
    prerequisite_gaps: tuple[str, ...] = ()
    decision: Decision | None = None
```

**Design rules:**
- The implemented state uses Pydantic validation, bounded enums, immutable context
  snapshots, and partial node updates. See `graph/state.py` for the source of truth.
- `LearningContext` holds topic-scoped mastery evidence, direct prerequisites, up to
  three confirmed misconception patterns, and up to six messages (1,000 characters each).
  Student input is bounded to 4,000 characters. It contains no complete database records.
- Missing mastery or zero evaluated attempts means unknown, including initialized
  database mastery rows with a default score of zero.
- Answer keys never enter state, prompts, responses, or checkpoints. Future evaluators
  fetch them privately from assessment storage for each evaluation.

---

## Teaching Actions

`decision.action` takes one of these values. A future `generate_response` node will
use it to select the right prompt template. Selecting an action alone does not
perform that action or assert that an assessment or memory update occurred.

| action | meaning |
|---|---|
| `explain` | Explain the concept at the student's level |
| `diagnose` | Ask a targeted diagnostic question |
| `practice` | Present a practice question |
| `hint` | Provide a hint for the current exercise |
| `review_prerequisite` | Redirect to an unmet prerequisite topic |
| `worked_example` | Walk through a fully solved example |
| `advance` | Acknowledge mastery; introduce the next concept |
| `fallback` | Generic helpful response (LLM recovery path) |

---

## Nodes (full v0.1 target; Day 4 subset described above)

### 1. `load_context`
**Type:** Deterministic (DB calls, no LLM)

Loads everything needed to reason about the student before any LLM call runs.

Reads:
- Student profile from `students`.
- Mastery scores for the current topic and its direct prerequisites from `student_topic_mastery`.
- Up to three confirmed misconceptions, with support ledger verification, for the current topic.
- Last 6 messages from `messages` for this session.
- Resolves `current_topic_code` from recent messages or the student's message (simple keyword/intent heuristic — no LLM needed here).

Populates: `student_profile`, `topic_mastery`, `recent_misconceptions`, `recent_messages`, `current_topic_code`, `current_topic_id`.

Failure mode: if student or session not found, raises `StudentNotFoundError` — handled at the FastAPI layer, not inside the graph.

---

### 2. `route_intent`
**Type:** Conditional edge (no separate node)

Reads explicit `intent`. Question and clarification intents follow the conversation
path. Answer intent follows the answer path; Day 4 terminates with an unavailable
assessment outcome. Unknown or unrecognized intents take the safe unsupported path.
Numeric/algebraic text does not imply answer submission, even with an active exercise.
When evaluation is implemented, it must also validate active exercise membership.

---

### 3. `diagnose_state`
**Type:** Deterministic first; LLM-assisted only when necessary

Determines the diagnostic signal:
- If topic mastery is absent or has no evaluated attempts → `"unknown"`.
- If mastery < 0.3 → `"low"`.
- If mastery < 0.65 → `"medium"`.
- Otherwise → `"high"`.

Checks prerequisites: a required prerequisite with evaluated attempts and mastery
< 0.4 enters `prerequisite_gaps`. Missing evidence does not establish a gap.

No LLM call in this node. The mastery signal drives action selection deterministically first.

Populates: `diagnostic_signal`, `prerequisite_gaps`.

---

### 4. `select_action`
**Type:** Deterministic rules (no LLM on Day 4)

Rule table (evaluated top-to-bottom, first match wins):

| condition | decision.action |
|---|---|
| Invalid or absent diagnostic signal | `fallback` |
| Hint requested with an active exercise | `hint` |
| Hint requested without an active exercise | `diagnose` (reason: exercise required) |
| Evidence-backed prerequisite gaps exist | `review_prerequisite` |
| Explicit request for explanation, worked example, practice, or diagnosis | requested action |
| Unknown mastery | `diagnose` |
| Advance explicitly requested and mastery is high | `advance` |
| Low or medium mastery | `explain` |
| High mastery | `practice` |

Explicit `requested_action` takes precedence over the whole-word `hint` convenience
heuristic. Advancement is a planning decision, not a mastery write or an assertion
that a new topic was selected. More nuanced teaching strategies remain Day 9 work.

Populates: `decision`.

---

### 5. `generate_response`
**Type:** LLM call

The main teaching response. Uses the subject's prompt template for `decision.action`.

Context passed to the LLM:
- Student name (if set).
- Current topic name and difficulty.
- Mastery signal (not the raw score — a qualitative label: "new to this", "developing", "solid").
- Up to 3 recent misconceptions (descriptions only, not raw DB records).
- Last 6 messages (conversation context).
- Instructional objective derived from `decision.action`.

If the selected action is `practice`, the future node selects an exercise from
`exercises` for the current topic and includes the question in the response. Only
the exercise identifier and public question text may enter state. The answer key
stays in assessment storage and is fetched privately by the evaluator.

Output: `assistant_response` (plain text, the student reads this).

All future model calls must use `invoke_chat_model` with the same settings used by
the provider factory: at most `1 + LLM_MAX_RETRIES` attempts, each bounded by
`LLM_TIMEOUT_SECONDS`, with bounded backoff. Only transient transport errors and
HTTP 429/500/502/503/504 retry. Invalid output and permanent errors fail immediately
as `LLMInvocationError`; generation nodes will define their fallback in Day 9.
Cancellation propagates. The wrapper never executes tools or retries database writes.

---

### 6. `evaluate_answer`
**Type:** Deterministic, bounded-process SymPy evaluation (implemented Day 6)

Entered from the `route_intent` conditional edge when the student submits an answer.

The injected handler validates the owned assignment, reads its reference answer
privately, and parses both expressions through the restricted grammar. It compares
exact rational values or polynomial coefficients in a bounded worker. Unsupported
student notation and runtime limits yield `ambiguous`; malformed reference answers
or rules fail the request and roll back. There is no LLM fallback or misconception
write on Day 6.

The service records one `exercise_attempts` row per new submission UUID. Populates:
`assessment`, containing only attempt/assignment/submission IDs, result, and bounded
reason code. Current input and recent context remain transient checkpoint channels.

---

### 7. `update_memory`
**Type:** Deterministic (implemented Day 7 for evaluated attempts)

Runs only after the answer-evaluation node. Its injected handler applies the exact
policy above, creates one auditable record per attempt, and returns its identifier.
Conversation messages cannot change mastery. The session layer persists conversation
records in the same transaction. Day 8 extends the injected handler with verified
misconception observations, summaries, and typed learning-event writes.

One correct difficulty-5 answer with no hints from a zero baseline yields 0.080;
one answer cannot establish high mastery. The small authored bank still allows
repeated questions to earn credit. Independent-item coverage and calibration must
improve before treating the score as a reliable competence measure.

---

### 8. `compose_final_response`
**Type:** Deterministic

Packages `assistant_response` with any metadata the API layer needs (session_id, updated mastery for the topic, next recommended action hint). No LLM call.

This is a thin node — the response text was already generated in `generate_response`; this just prepares the structured API output.

---

## Graph Edges

```
load_context
    → route_intent (conditional)
        → diagnose_state → select_action → generate_response → update_memory → compose_final_response
        → evaluate_answer → update_memory → compose_final_response
```

`update_memory` and `compose_final_response` are shared by both paths.

---

## Checkpointing Strategy (Day 5)

LangGraph's `AsyncPostgresSaver` is keyed on the server-generated
`thread_id = f"{student_id}:{session_id}"`. A PostgreSQL ownership row anchors the
thread to the session; checkpoint tables reference that row with cascading deletion.
All session, message, and checkpoint operations use the same transaction. The
checkpointer library is pinned to 3.2.1, and its schema migrations 0–9 are managed by
the application's Alembic revision rather than created during request handling.

What is checkpointed: the typed `TutoringState` after each deterministic graph run,
with the `student_message` and `context` channels redacted to `None` before database
serialization. Durable conversation text and the latest six-message context remain
only in `messages`. The session service reloads current context on each turn and
restores continuity identifiers and decision metadata from checkpoints. The workflow
does not yet create exercises.

What is NOT checkpointed: the current student message, recent message text, complete
ORM records, full histories, answer keys, or evaluation details. Checkpoint
serialization disables pickle and restricts model reconstruction to approved
continuity/decision types. Student and session ownership are checked before checkpoint
lookup or write. A follow-up Alembic migration redacts transient text saved by the
original Day 5 implementation from checkpoint rows, blobs, and pending writes.

| Data | Checkpointed? | Authoritative location |
|---|---|---|
| Current student message | No | `messages` |
| Recent six-message text | No | `messages`; reloaded on each turn |
| Entire conversation history | No | `messages`; query is bounded to six records |
| Assessment answer keys | No | Assessment storage, when implemented |
| Current topic identifier | Yes | Checkpoint |
| Structured diagnosis and decision | Yes | Checkpoint |
| Student/session identifiers | Yes; verified against the owned session | Checkpoint |

Recent durable messages are stored separately in `messages` with a database-generated
sequence, so each session retrieves its last six messages in insertion order.
Psycopg uses a selector event loop on Windows; run the API with
`python scripts/run_api.py` and use the platform-specific pytest loop factory in
integration tests.

---

## Loop Prevention

The graph has no cycles. It is a DAG per turn. Stateful continuity is managed by checkpointing between turns, not by looping within a turn. This eliminates runaway execution risk.

---

## Testability

Day 4 nodes accept `TutoringState` and return partial updates. Only `load_context`
needs an injected service (`ContextLoader`); diagnosis and action selection are
pure deterministic functions. Graph tests inspect streamed node updates to verify
conditional paths and termination without database or model calls.

`get_chat_model(settings)` returns a LangChain `BaseChatModel`; tests inject a fake
chat model into `invoke_chat_model`. Construction and deterministic tests never
contact Ollama. Anthropic remains unsupported until its provider is implemented.
