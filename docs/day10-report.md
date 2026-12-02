# Day 10: adaptive tutoring and learning proposals

Branch: `feature/day10-adaptive-tutoring`, created from clean Day 9 commit
`4549520d1222639c57b450658f3fd22ef96953c1`.
Implementation commit: `ce3536fa79ac5a057224d9af5558172e9ec769d0`, published to GitHub.

## What changed

The existing graph now participates in a unified `/internal/v1/tutoring/adapt` operation.
Conversation turns reuse context loading, diagnosis, deterministic teaching selection and
optional generation. Answer turns reuse its isolated SymPy path, then the application
method calculates mastery, analyzes observation evidence and plans the next step. No
second graph, database transaction or persisted session is introduced.

```text
authorized snapshot and turn
  -> validate student/session/topic/exercise/assignment/version
  -> existing tutoring graph
       conversation: diagnosis -> deterministic decision -> optional teaching
       explicit answer: isolated mathematical evaluation
  -> pure heuristic-v1 mastery proposal (answers only)
  -> authored-match-v1 observation analysis (answers only)
  -> adaptive-rules-v1 next-step recommendation
  -> unified result, persistence=not_committed
```

New modules are `contracts/adaptive.py`, `contracts/exercises.py`, `teaching/planner.py`,
`teaching/hints.py`, and the explicit `adapters/synthetic_learning.py` demo harness.
`agent/service.py` and `main.py` compose the existing services and expose the endpoint.
Context and teaching contracts, prompt projection/generation, synthetic fixtures,
exporter, smoke script, CI and integration documentation are extended. Existing math,
mastery, confidence, action-selection and LLM invocation policies remain intact.

## Next-action rules

Planner version is `adaptive-rules-v1`, independent of mastery/detector policy versions.

| Situation | Recommendation |
|---|---|
| Ambiguous answer, including timeout/crash/unsupported notation | Clarify/reformat; no decisive score/count/time change |
| Unsupported intent | Existing fallback |
| Explicit active-exercise hint on conversation | Hint retains existing priority |
| Verified prerequisite weakness | Review that prerequisite |
| Explicit explanation/practice/example/diagnostic request | Preserve that request |
| Confirmed unresolved repeated pattern | Worked example, with no claim about mental cause |
| Incorrect without confirmed pattern | Explanation; never advance |
| Correct and high proposed mastery, no higher-priority concern | Advance recommendation |
| Other correct answer | Another independent practice recommendation |
| Unknown mastery conversation | Diagnosis under existing strategy |

`next_action` is typed, versioned, reason-coded and `recommendation_only`. Its basis
distinguishes an authorized snapshot from uncommitted learning. A suggested practice is
not an assignment. A proposed second observation may permit confirmation in this result,
but Java must verify/commit before supplying it as memory on a later turn.

## Assessment and learning boundaries

Adaptive answers require trusted assessment input plus aware `attempted_at`/`hints_used`.
Question, assessment and context must agree on exercise, assignment and topic. Difficulty
comes from the authorized question. Previous mastery score/count/time come from context,
not model output or a separate unverified client count. Finer-than-.001 scores and
inconsistent zero-count evidence are rejected. Absent mastery is an unknown zero baseline.
Omitting `last_attempt_at` attests no known decisive time, so no recency bonus is applied.

SymPy evaluation remains a bounded computation, not a committed attempt. The unchanged
`heuristic-v1` calculation returns proposed Decimal score/weights/audit metadata.
`authored-match-v1` counts distinct verified exercises and retains .400/.600/.800/.900
confidence thresholds. Current incorrect matches are candidates. Correct answers do not
erase or decay old evidence. Learning events remain typed key-free proposals; aggregate
and nested event metadata must be consumed once per idempotency key.

Snapshot versions are echoed, never certified current. Loaded snapshots are checked for
mismatch; stale inline context cannot be detected by an otherwise matching AI request.
Java must own optimistic concurrency, original attempt lookup, idempotency, transactions,
event creation, history and deletion. A known attempt in the supplied observation ledger
is rejected with 409 `attempt_already_observed` to avoid visible double scoring. This
is not a complete replay store: correct/unmatched attempts need Java's guards too.

## Trusted hints

Optional `active_exercise` has exercise/assignment/topic IDs, question text, difficulty
and reviewed safe authored hints. Extra answer/rubric/signature fields are rejected.
No reference expression is projected into prompts. Prompt version is `day10-teaching-v1`.

For an active exercise, the model can select only one approved hint verbatim. Numeric
and obvious solution-like hints are excluded before prompting. Generated numeric answers,
extra solution steps or any text outside the remaining exact allowlist trigger
`hint_safety_rejected`. Missing question still returns `active_exercise_context_missing`.
Missing safe author hints returns a fallback without a model call. This deliberately
limits hint flexibility; author review is essential and prompt instructions alone are
not a semantic no-leakage proof. Free-form teaching prose remains mathematically unverified.

## Synthetic continuity

`python scripts/demo_adaptive.py` runs five API turns using a fake model and real math
evaluation. Each `apply_turn` is an explicit, non-durable simulation of backend consumption.
Exercise presentation and consumption advance versions, so stale snapshots are observable.

| Turn | Observed behavior |
|---|---|
| Help with low fractions mastery | Explain, initial score .250 |
| First authored fraction error | Incorrect; proposed .220; .400 tentative |
| Different exercise, same authored pattern | Incorrect; proposed .180; .600 confirmed candidate |
| Next supplied updated snapshot | Worked example generated using repeated pattern context |
| Correct trusted answer | Proposed .240; confirmed evidence retained; next recommendation reflects unresolved support |

`--live` optionally uses configured Ollama without downloading/substituting a model.
Actual generated/fallback status is printed. A fresh scenario/service has no durable
student state; a restart requires the scoped snapshot to be supplied again. Separate
student/session fixtures are isolated. Exact simulated application replay makes no
additional score/observation/version change; conflicting replay fails.

## Verification and limitations

Baseline: **316 passed, zero failures/skips in 51.53s**, Ruff and mypy passed. The Day 9
Actions run for the exact reviewed commit was independently verified successful:
https://github.com/MuhammadAhmedAbbasi/MentorOS/actions/runs/46792707779

The Day 10 focused suite has **71 passing tests**, including real spawned
math evaluation, planner priorities, scoring weights/recency, trusted hints, replay,
API auth/errors/privacy, HTTP/mock contracts, explicit synthetic versions, student/session
isolation and fresh-process context reconstruction. Final full-suite and package checks
are recorded in [progress](progress.md): **387 passed**, including an installed-wheel
run, with Ruff, mypy, dependency checks, demos, HTTP smoke and contract export passing. CI runs without Ollama, Java or PostgreSQL.

GitHub Actions for implementation commit `ce3536f` was verified **completed/success**:
https://github.com/MuhammadAhmedAbbasi/MentorOS/actions/runs/46796344727
The optional live five-turn demo also completed using explicitly configured
`qwen2.5:3b`; both the initial explanation and adapted worked example were generated,
and the final simulated score was .240. This is two observed outputs, not a quality
benchmark or a production readiness claim. A documentation-only follow-up records
these verification results.

Existing endpoint envelopes are preserved. Optional context fields and new prompt/fallback
values require coordinated strict consumer rollout. No authoritative progress is saved
by Python. Generated prose is not a proof, confidence is not a calibrated probability,
and correct answers do not resolve misconceptions. This is a Day 11 evaluation/reliability
foundation, not a production educational-quality claim. No Day 11 work is included.
