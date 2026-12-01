# MentorOS v0.1 — Database Schema

PostgreSQL via SQLAlchemy 2.x async. Migrations managed by Alembic. Student data isolated by `student_id` on every student-owned table.

## v0.1 Tables

### `students`
The identity record. Stub-auth: no password column yet.

| column | type | notes |
|---|---|---|
| id | UUID PK | |
| display_name | text | nullable |
| created_at | timestamptz | default now() |

### `subjects`
Mathematics only in v0.1.

| column | type | notes |
|---|---|---|
| id | UUID PK | |
| name | text unique | "Mathematics" |
| code | text unique | "math" |

### `topics`
A topic is a teachable unit within a subject.

| column | type | notes |
|---|---|---|
| id | UUID PK | |
| subject_id | UUID FK → subjects.id | |
| code | text | e.g. "linear_equations"; unique with subject_id |
| name | text | |
| difficulty | smallint | 1-10, used by mastery heuristic |
| description | text | |

### `topic_prerequisites`
Self-referential many-to-many on topics. Acyclic; enforced in application code, not a DB constraint.

| column | type | notes |
|---|---|---|
| topic_id | UUID FK → topics.id | |
| prerequisite_id | UUID FK → topics.id | |
| PK | (topic_id, prerequisite_id) | |

### `tutoring_sessions`
A tutoring conversation. Group of messages.

| column | type | notes |
|---|---|---|
| id | UUID PK | |
| student_id | UUID FK → students.id | indexed |
| subject_id | UUID FK → subjects.id | |
| started_at | timestamptz | default now() |
| ended_at | timestamptz | nullable |

### `messages`
The conversation log. Both student and assistant messages.

| column | type | notes |
|---|---|---|
| id | UUID PK | |
| session_id | UUID FK → tutoring_sessions.id | indexed |
| sequence | bigint identity unique | insertion order; indexed with student_id/session_id |
| student_id | UUID | denormalized for scoped queries; indexed |
| role | text | "student" \| "assistant" |
| content | text | |
| created_at | timestamptz | default now() |

### `exercises`
A practice question derived from a template. Owned by curriculum, not by a student.

| column | type | notes |
|---|---|---|
| id | UUID PK | |
| topic_id | UUID FK → topics.id | |
| question_text | text | rendered question |
| answer_expression | text | canonical answer in the restricted assessment grammar; never checkpointed |
| difficulty | smallint | 1-10 |
| params | jsonb | Day 6 supports only answer_variable (x/y/z or null); unknown options rejected |

### `exercise_assignments` (Day 6)

An exercise presented to an owned student/session. Composite session ownership is
enforced by a database foreign key. A partial unique index on session_id permits
only one assignment with `completed_at IS NULL` per session.

| column | type | notes |
|---|---|---|
| id | UUID PK | public assignment identifier |
| student_id, session_id | UUID | compound FK to tutoring_sessions(student_id,id), cascade deletion |
| exercise_id | UUID FK → exercises.id | referenced question; delete restricted |
| created_at | timestamptz | default now() |
| completed_at | timestamptz | null while active; ambiguous answers keep it open |

No answer key is duplicated in assignment rows. Reference answers stay in exercises.

### `exercise_attempts`
A student's attempt at an exercise. The authoritative event source for mastery updates.

| column | type | notes |
|---|---|---|
| id | UUID PK | also the idempotency key for mastery updates |
| exercise_id | UUID FK → exercises.id | |
| assignment_id | UUID | nullable for pre-Day-6 attempts only |
| submission_id | UUID | unique with student_id; stable on transport retries |
| evaluation_reason | text | bounded evaluator reason; no raw reference or generated explanation |
| student_id | UUID | denormalized, indexed |
| session_id | UUID FK → tutoring_sessions.id | |
| student_answer | text | raw answer as submitted |
| result | text | "correct" \| "incorrect" \| "ambiguous" |
| hints_used | int | default 0 |
| created_at | timestamptz | default now() |

Day 6 attempts reference the owned assignment using a composite foreign key on
`(student_id,session_id,assignment_id,exercise_id)`. A request replay must match the
original session, assignment, and exact submitted answer. Attempts, answer messages,
assignment completion, and checkpoints commit in a single transaction. Mastery and
misconception writes remain later milestones.

### `student_topic_mastery`
One row per student per topic. The derived, auditable mastery estimate.

| column | type | notes |
|---|---|---|
| student_id | UUID | composite PK with topic_id |
| topic_id | UUID | |
| mastery_score | numeric(4,3) | 0.000-1.000 |
| attempts_count | int | nonnegative; correct/incorrect evidence only |
| last_attempt_at | timestamptz | nullable; latest decisive attempt, never moved backward |
| updated_at | timestamptz | default now() |

### `mastery_updates`
Audit log for every mastery write. Never updated, only inserted.

| column | type | notes |
|---|---|---|
| id | UUID PK | |
| student_id | UUID | indexed |
| topic_id | UUID | |
| attempt_id | UUID FK → exercise_attempts.id | unique; enforces one mastery update per attempt |
| sequence | bigint identity unique | stable order for new writes; indexed with student_id/topic_id |
| policy_version | text | heuristic-v1 for Day 7; legacy for previous audit rows |
| evidence | jsonb | typed scoring inputs/weights/counts/timestamps; no raw answer text |
| previous_score | numeric(4,3) | constrained to [0,1] |
| new_score | numeric(4,3) | constrained to [0,1] |
| created_at | timestamptz | default now() |

A composite FK on `(student_id,attempt_id)` references exercise_attempts(student_id,id).
The scoring service serializes writes on the student/topic mastery row, rechecks
idempotency under that lock, and inserts the audit and current score in the same
transaction as assessment/checkpoint writes. Ambiguous results have zero-change
audit entries and do not add decisive evidence. Legacy evidence remains empty;
no migration fabricates historical policy inputs or scores old unprocessed attempts.

### `misconceptions`
A catalog of known misconception types per topic. Shared, not student-specific.

| column | type | notes |
|---|---|---|
| id | UUID PK | |
| topic_id | UUID FK → topics.id | |
| code | text | e.g. "sign_error", "distributive_vs_exponent" |
| description | text | |

### `student_misconceptions`
Summary of a possible student error pattern. Day 8 visibility requires confidence
≥0.600, at least two independent exercise observations, and a matching ledger count.
Legacy summaries without supporting observations are retained but never confirmed.

| column | type | notes |
|---|---|---|
| id | UUID PK | |
| student_id | UUID | indexed |
| topic_id | UUID | |
| misconception_id | UUID FK → misconceptions.id | |
| confidence | numeric(4,3) | 0.000-1.000 |
| evidence_count | int | default 1 |
| first_seen_at | timestamptz | default now() |
| last_seen_at | timestamptz | default now() |
| UK | (student_id, misconception_id) | one row per pair |

The compound topic/catalog foreign key prevents a summary from claiming another
topic's misconception. New summary confidence is min(0.9, 0.4+0.2*(count-1)).

### `misconception_observations` (Day 8)

| column | type | notes |
|---|---|---|
| id | UUID PK | observation identity |
| student_id | UUID FK | cascades with student |
| topic_id, misconception_id | UUID | compound catalog FK; wrong-topic references rejected |
| attempt_id, exercise_id | UUID | compound FK with student_id to exact owned attempt/exercise |
| detector_version | text | authored-match-v1 |
| observed_at | timestamptz | original attempt timestamp |
| created_at | timestamptz | insertion timestamp |
| UK | student_id, misconception_id, exercise_id | one support per distinct authored exercise |
| UK | attempt_id, misconception_id | no repeated evidence from a submission |

Observations do not contain student answers, reference expressions, or error-pattern
expressions. Attempts hold only the matched catalog codes and detector version in
new `misconception_codes`/`detector_version` fields. Exercise rule patterns remain
private server configuration. Student/session deletion cascades to observations
through the owned attempt. A summary with removed support is hidden until recomputed.

### `learning_events`
Append-only event log for observability and replay. Not authoritative for state; derived tables are.

| column | type | notes |
|---|---|---|
| id | bigserial PK | |
| student_id | UUID | indexed |
| session_id | UUID | nullable |
| event_type | text | Day 8 writes attempt_evaluated, mastery_updated, misconception_observed |
| idempotency_key | text unique | nullable; caller-supplied so retried writes don't duplicate events |

Day 8 events use a compound `(student_id,session_id)` ownership FK; session deletion
cascades its events rather than leaving an orphaned private history. New typed
payloads contain only IDs, result/score metadata, and version labels. Observation
events are internal and excluded from the student-facing event feed. The service
appends events only; this is an application convention, not a DB immutability trigger.
| payload | jsonb | event-specific data |
| created_at | timestamptz | default now() |

## Deferred to v0.2

### `student_memories` (pgvector)
Semantic memory table with an `embedding vector(1024)` column (qwen3-embedding:0.6b dimensions). Not created in the v0.1 migration: an unused table adds migration and maintenance cost with no benefit. It will get its own migration, which also runs `CREATE EXTENSION vector`, when semantic retrieval is built. The Docker image already ships pgvector 0.8.

## Implementation Notes (Day 3)

- ORM models live in their owning domain: `domains/<domain>/models.py`. `src/mentoros/models.py` imports all of them so Alembic sees the complete schema.
- Constraint names follow a fixed naming convention (`pk_`, `fk_`, `uq_`, `ck_`, `ix_`) so migrations are stable and reviewable.
- Student-owned tables use `ON DELETE CASCADE` from `students`, so deleting a student removes their learning data. Curriculum references use `RESTRICT` where deleting would orphan history.
- Enum-like text columns (`messages.role`, `exercise_attempts.result`) are guarded by CHECK constraints instead of PostgreSQL ENUM types, which are awkward to change in migrations.

## Invariants

- Every student-owned query filters by `student_id`. Enforced in repository layers, not relied upon from callers.
- One mastery update per attempt: `mastery_updates.attempt_id` is unique.
- Mastery is derived; `student_topic_mastery` holds the current value and is updated in the same transaction as the `mastery_updates` audit row.
- Misconceptions with `evidence_count < 2` are internal-only.
- Prerequisite graph is acyclic; validated in the curriculum seed loader.
