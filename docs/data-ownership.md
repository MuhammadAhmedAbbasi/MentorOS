# Data ownership

Day14 implements the Java side of this boundary in backend/: accounts/profiles,
session/assignment/history, authored catalog, assessment attempts and atomic learning
evidence/replay. Historical "future Java" descriptions below identify the ownership
contract, not an instruction to recreate Python persistence. Java uses inline trusted
snapshots; the optional callback context endpoint remains unimplemented. Public APIs
project only committed student-safe data; no raw internal AI response is proxied.

| Data or behavior | Python AI | Future Java backend |
|---|---|---|
| Student/parent/teacher identity and authorization | Authenticate calling service | Authoritative accounts and access policy |
| Sessions, messages, recent history | Bounded transient context interpretation | CRUD, ordering, retention, deletion, pagination |
| Subjects, topics, prerequisites, exercises, assignments | Interpret trusted snapshot and authored patterns | Authoritative catalog, answer keys, ownership and selection |
| Mathematical correctness | Restricted parser and isolated deterministic evaluator | Validate assignment and persist attempt/result |
| Mastery | Exact `heuristic-v1` proposed calculation and details | Current value, optimistic versioning, atomic audit, idempotency |
| Misconception intelligence | Signature matching, distinct evidence gate, confidence and strategy | Catalog/ledger ownership, unique evidence, summary and deletion |
| Learning events | Typed key-free proposals | IDs, sequence, storage, transactional creation and feeds |
| Tutoring | Typed graph, diagnosis/action, bounded prompt and generated teaching proposal | Persist messages and authorized execution metadata |
| Database/checkpoints | None in this runtime | PostgreSQL and migrations; backend continuity snapshots |
| Mock state | Explicit synthetic per-instance non-durable fixtures | Never authoritative |

Day 10 `/adapt` composes existing calculations; it does not change this ownership.
Next action is a recommendation, confirmed candidate evidence still needs Java commit,
and the `SyntheticLearningScenario` demo explicitly consumes proposals into temporary
versioned fixtures. It is not an account/session/attempt database. Question metadata and
author-approved solution-free hints originate from authorized backend context; private
grading expressions stay only in the transient assessment request.

The frontend eventually calls Java, not these internal AI endpoints. Every Python
operation returns `persistence: "not_committed"`. A UUID field identifies evidence;
it does not prove the record exists or was committed. Java must verify stored facts.

Raw answer/reference expressions never enter event proposals. Candidate observations
are internal behavioral hypotheses. Do not forward tentative internal outputs into
student-facing history. Contexts may include bounded recent conversation only during
execution; this service has no history endpoint or retained conversation database.
Java owns access auditing, export/deletion and all student-data lifecycle rules.

Student/session deletion must remove dependent attempts, messages, mastery/audit data,
misconception observations/summaries and learning events as appropriate. Removing
support must suppress or recompute stale summaries before confirmed context is served.
Any later AI-side storage or external tracing requires an explicit deletion contract.
