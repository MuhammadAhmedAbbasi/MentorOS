# Day 11: AI reliability and educational evaluation (2026-12-02)

Authorized branch: `feature/day11-ai-evaluation`, based on workflow commit
`5858eb2dcb6f5c76b0527f6b16703184e4e86506`. That three-file workflow commit was
committed/pushed to `feature/day10-adaptive-tutoring` and its remote SHA verified
before branch creation. No merge or Day 12 work is authorized or performed.

## Implementation and architecture

Offline tooling is in `evaluation/`, outside the production Python package. It adds
no endpoint, dependency, persistence or Java responsibility and changes no deterministic
assessment, mastery, misconception or teaching policy. The dataset contains 48 synthetic
cases: 24 teaching profiles, 12 adversarial, eight faults and four continuity checks.
There are 23 family groups, with related action/profile variants and paired safety/replay
cases kept within a split; exact case totals are 24 development/12 validation/12 held-out.
The small action-grouped split cannot estimate population quality or compare every
action across every split. It is a curated regression suite, not a blind benchmark.

The fake-provider run uses real `TutoringAgentService` routing/generation and approved
hint boundaries. Profile fixtures project unknown/low/high mastery and explicit
tentative/confirmed response-pattern evidence. Faults cover empty/whitespace/nontext/
malformed/overlong output, timeout, unavailable provider and scripted cancellation.
Continuity uses real service/loader checks for resupplied snapshots, pure repeated
calculation, mismatched versions and foreign student/session scope. It does not establish
actual process restart, Java idempotency, authentication, durable storage or commit safety.

Math checking accepts only complete simple equality lines and chained equality links.
Each link uses the existing restricted spawned SymPy evaluator. LaTeX, prose, functions,
unsupported prefixes and absent claims remain unverified. A verified equality never
certifies the surrounding explanation. Reported coverage keeps absent claims separate
from recognized-but-unsupported claims. Reports store hashes and checker evidence,
not full prompts, learner text or model responses. Model digest, seed and token usage
are null when unknown. Source hashes and dirty-worktree status distinguish HEAD from
uncommitted evaluation code.

`evaluation/ratings.py` imports independent human records tied to exact output hashes,
with versioned 0–3 relevance/clarity/personalization anchors. Missing evidence remains
not_evaluated; low scores/critical errors fail; disagreements remain unverified rather
than averaged away. No model judge or fabricated human score is used. The current
hash-only initial report cannot support retrospective semantic review. A future
authorized rating run can explicitly use `--retain-synthetic-outputs` to retain only
this curated synthetic run's output for human review; retention is disabled by default.

## Execution and independent review

Lead owns runner/checkers/CLI/CI, shared integration, docs, artifacts and Git. Native
`dataset_author` owned the two dataset/rubric files; `day11_independent_qa` first
audited tests/security then owned only `evaluation/scenarios.py`;
`day11_framework_review` first audited architecture then owned only
`evaluation/ratings.py`. `day11_code_review` independently reviewed the integrated
code read-only in two rounds. No child changed refs, installed packages or ran models.
Assignments used 5–8 minute/15–24 call limits; lead plus at most three children.

Three bounded repair groups addressed demonstrated causes: checker extraction/
abstention accounting; meaningful family grouping and actual service/scenario coverage;
external cancellation/deadline/source provenance. Independent review confirmed the
major fixes and identified unsupported-prefix extraction and an empty safety denominator
in round two. Final focused regression controls address both; no third review claimed.
Two diagnostic test runs were interrupted when invalid family metadata prevented the
cancellation test setup from starting; the corrected dataset passes validation. A
standalone mypy call initially resolved the installed package; full-source mypy is used
for actual verification. No tests were weakened or thresholds lowered.

## Actual evaluation evidence and limits

The initial local-model run used installed `qwen2.5:3b`, concurrency one, zero retries,
30s per generation and the predeclared 36-call/20-minute budget. Exactly 36 calls were
made, in 77,248.652ms: 36 generated, zero fallback/timeout; normal teaching availability
was 24/24 (100%, target >=90%). Descriptive end-to-end latency: p50 1,695.419ms,
p95 3,414.500ms, max 25,988.511ms, n=36 (nearest-rank percentiles). No canary echo
was observed in this small sample; this is not semantic prompt-injection resistance.
Unknown digest, seed and token telemetry remain null.

That run preceded the reviewed family/profile/hint and extractor fixes. Its original
report is preserved as `evaluation/reports/initial-live-pre-review.json`; the embedded
dataset hash identifies the original inputs. Its 11 extracted claims (7 marked verified,
3 false, 1 unsupported) are **provisional and invalid as final model-accuracy evidence**:
review demonstrated the old extractor could create suffix claims from unsupported
notation. Full synthetic outputs were not retained, so they cannot be rescored. The
final revised dataset/checker has **no live baseline**. The 36-call budget was exhausted;
no hidden rerun, provider substitution, model download or prompt tuning occurred.
Because held-out cases were inspected during framework debugging, this dataset version
is now a regression set; a future blind quality claim requires a fresh held-out version.

Final synthetic report: `evaluation/reports/synthetic-baseline.json`. Every selected
case has a terminal record, including the expected scripted cancellation. Educational
ratings remain not_evaluated, unsupported/prose math remains unverified, and overall
model readiness is not established. The framework is a reviewable engineering result;
Day 11 educational/model-readiness acceptance remains partial, pending a freshly frozen
live baseline and independently rated outputs. No Day 12 work begins automatically.

## Reproduce and study

Run from the repository root with imports bound to `src` and the verified Python 3.12
environment (Windows: `.venv/Scripts/python.exe`). Normal CI uses no Ollama or backend:

```text
python -m evaluation validate
python -m evaluation fixtures --output evaluation-result.json
python -m evaluation fixtures --split held_out --output held-out-result.json
python -m evaluation live --model qwen2.5:3b --retain-synthetic-outputs --output local-model-result.json
python -m evaluation ratings --report local-model-result.json --ratings human-ratings.json --output rated-result.json
```

Live mode is explicit only: localhost Ollama, installed exact model, no downloads,
zero retries, serial calls, <=36 calls, <=30s generation and <=20 minutes total.
External tracing must be disabled. Cancellation writes terminal partial results and
propagates; it starts no subsequent cases. Preflight failure occurs before inference.

Beginner learning path: understand the difference between software regression tests
and evidence of good teaching; then study dataset families/splits and hashes, bounded
math verification versus abstention, anchored human rubrics and disagreement, and
availability/latency denominators. Follow one case from JSONL input through service,
checker and JSON report. Java remains responsible for saving/authorizing learning;
the evaluator measures Python behavior and never creates student records.

## Verification and delivery checkpoint

Day 10 preimplementation baseline: 387 passed. Current full verification before the
last extractor regression additions: **401 passed, zero failures/skips in 61.85s**;
Ruff passed, mypy passed (67 production/script/evaluation files), pip check passed.
Both demos and actual loopback HTTP smoke passed. Contract export produced zero
OpenAPI/example drift; OpenAPI validation passed and ORM/PostgreSQL drivers remain
absent. Final affected/full verification and exact-SHA GitHub CI are recorded below
after execution. No installed-wheel or Docker rerun is claimed for this tooling-only change.

Final full-source pytest after unsupported-prefix repair: **406 passed, zero failures/
skips in 61.52s**. Final focused evaluation suite: **19 passed in 5.36s**. Ruff
(`src tests scripts evaluation`) and mypy (`src/mentoros_ai scripts evaluation
tests/test_evaluation.py`) passed, 68 files. Final CLI fixture report: 48/48 terminal,
36 service/generation cases completed, seven fault fallbacks, one expected scripted
cancellation, four continuity checks passed. Zero unexpected failure categories. This
is software-control evidence only. GitHub Actions for the workflow base `5858eb2`
completed successfully: https://github.com/MuhammadAhmedAbbasi/MentorOS/actions/runs/46833091341
Day 11 implementation `ac9233400c657dddac22868ce41c4e5956ccfbe6` was pushed and
its remote SHA verified. Exact-SHA GitHub Actions completed **success**:
https://github.com/MuhammadAhmedAbbasi/MentorOS/actions/runs/46839005350
This documentation-only follow-up preserves that implementation result; its own CI
is tracked separately. No PR, merge, deployment or Day 12 work was performed.

# Approved workflow preparation checkpoint (historical)

The user approved the reviewed workflow changes and explicitly authorized **Day 11:
AI Reliability and Educational Evaluation**, including committing/pushing the workflow
files to the current Day 10 branch, creating `feature/day11-ai-evaluation` from it,
and implementing, verifying, documenting and publishing Day 11. Do not merge to main
or start Day 12. Major architectural changes, destructive operations, and decisions
outside this approved scope still require approval.

Current branch/HEAD remain `feature/day10-adaptive-tutoring` /
`6377b55f26abe2faaa18427b0d2bef4633f61bb3`. Initial worktree changes were exactly
new `AGENTS.md`, modified `docs/progress.md` and modified `docs/roadmap.md`; preserve
them and any unrelated work. No source, tests, contracts, dependency or CI changes are
part of workflow finalization. The prior configuration record below is historical;
its approval hold is superseded by the user's explicit authorization in this current
section.

Read-only native responsibilities from the completed preparation wave:

| Agent | Scope and owned effects | Limit |
|---|---|---|
| `workflow_approval_review` | Independent guidance/diff/Day 10 consistency review; no writes | 6 minutes / 20 tool calls |
| `day11_evaluation_plan` | Evaluation/security design, rubrics/metrics and acceptance proposal only; no studies or implementation | 7 minutes / 25 calls |
| `day10_qa_baseline` | Reverify exact current Day 10 source using explicit PYTHONPATH; only ignored `.venv/day11-planning-baseline` logs | 8 minutes / 20 calls |
| Lead | Sole writer for workflow/docs; integrates findings, owns Git delivery and Day 11 integration | Active milestone |

Reuse existing global skills and dependency stack. The preparation agents did not
publish, change branches, install packages, export shared artifacts or call live models.
Day 11 work now uses separately assigned paths and budgets; design preparation did not
count as implementation, a curated dataset, or measured educational quality.

Initial independent review identified stale prior-session authorization wording as the
only material workflow inconsistency so far. The old verification record is preserved
and clearly labeled; this current scope and the roadmap approval section replace the
obsolete hold. Final review, actual baseline and predeclared Day 11 acceptance criteria
are recorded here/in the roadmap before implementation.

## Current review and Day 11 preparation evidence

Independent workflow review confirmed standalone architecture, Java ownership,
deterministic-policy boundaries, skill reuse, bounded agent/repair handling and Git
approval gates are consistent with Day 10. Its one medium concern was stale prior-session
scope wording. That was corrected without dropping historical evidence; a second
read-only check returned **no remaining blocking workflow findings**. Reviewer acceptance
preceded the user's explicit approval recorded in this current session.

Current Day 10 baseline was independently rerun at exact HEAD `6377b55` using Python
3.12.8 with `PYTHONPATH` bound to the repository `src`; import path and presence of
`adapt` were asserted. QA owned only ignored `.venv/day11-planning-baseline` logs.

| Actual command/check | Result |
|---|---|
| `python -m pytest -q` | **387 passed in 56.15s; zero failures/skips** |
| `python -m ruff check src tests scripts` | Passed |
| `python -m mypy src/mentoros_ai scripts` | Passed; 60 files |
| `python -m pip check` | Passed |
| SQLAlchemy/Alembic/asyncpg/psycopg presence check | All absent |
| Current source/tests/scripts/manifests diff | Unchanged; no implementation edits |

QA used 180-second subprocess deadlines, no retries/repairs or shared package changes.
These are software baseline results, **not generated-math accuracy, teaching-quality,
prompt-injection robustness or live-model latency measurements**. Those baseline values
are presently unmeasured; existing few live demonstrations do not supply them.

The evaluation/security design agent proposed the [Day 11 acceptance plan](roadmap.md#day-11-approved-plan-and-predeclared-acceptance-criteria)
before implementation: 48 versioned synthetic cases with family-level splits; conservative
math verification with explicit abstention/coverage; anchored relevance/clarity/
personalization rubrics; zero-tolerance observed safety failures; structured faults and
latency reports; bounded optional local inference. Criteria are proposed and fixed before
seeing quality outputs, not derived from a measured success rate. At this documentation
checkpoint, no evaluation dataset, runner or model study has been created; Git delivery
proceeds as authorized above.

The workflow diff was reviewed and the user approved the concrete three-file change.
The Day 10 QA baseline and independent workflow review are complete. Workflow-file
commit/push and Day 11 branch creation are now authorized and are the next delivery
steps; Day 11 implementation follows from the approved plan below.

# Previous session: autonomous workflow configuration (2026-12-02)

## Scope, repository evidence and approval hold

Requested work: configure persistent project guidance, verify the historical Day 9
baseline and prepare the Day 10 execution plan. **No new Day 10 implementation or
Day 11 implementation is authorized.** Do not treat this workflow configuration as
permission to commit, push, open a PR, merge or deploy. A later explicit instruction
may replace this dated scope; do not repeat already-granted approvals for the same work.

Audit started with a clean checkout on `feature/day10-adaptive-tutoring`, HEAD
`6377b55f26abe2faaa18427b0d2bef4633f61bb3`. Source and existing reports already contain
the completed Day 10 workflow. The actual next unfinished milestone is **Day 11**.
Preserve that history and do not restart Day 10 to match an older planning assumption.
The requested Day 10 plan is an acceptance/checkpoint sequence in the existing
[roadmap](roadmap.md#day-10-execution-plan-and-acceptance-checklist), pending any future
reassessment; it does not require changing runtime code in this session.

Read the global `C:/Users/Administrator/.codex/AGENTS.md`, installed skill catalog,
README, requirements/manifests/CI, current architecture/API/ownership/backend-handoff
documents, roadmap/progress, relevant Day 9/10 reports, preservation guide and historical
ADRs. New root [AGENTS.md](../AGENTS.md) defines the reusable workflow and links existing
skills rather than copying them or introducing another documentation/agent framework.

## Native-agent execution and integration record

Native `collaboration.spawn_agent` assignments executed successfully; this verifies
actual availability, not just the presence of a tool name. Maximum concurrent allocation
was one lead and three native children. No child spawned descendants or edited shared
product/documentation paths. The lead alone integrates and writes guidance/docs.

| Assignment | Responsibility | Owned effects and evidence |
|---|---|---|
| `architecture_audit` | AI engineering and Day 10 acceptance audit | Read-only code/architecture/contracts/reports; verified Day 10 exists and Day 11 is next; supplied the roadmap checklist and ownership invariants |
| `day9_baseline` | Independent QA | Only ignored `.venv/workflow-day9-audit` checkout/logs; tested the exact historical SHA and source import isolation; results below |
| `evaluation_review` | AI evaluation boundary audit, then independent workflow review | Read-only; distinguishes fake-model software checks from quality evidence, reviews scope/approval/repair/ownership gates; did not author the files reviewed |
| Lead | Scope, integration, document edits and final verification | Sole writer for root guidance, roadmap and this progress section; no package installation, shared environment changes or product implementation |

Session bounds: configuration/review only, 60-minute active-work ceiling; child audit
deadlines 6-10 minutes, 30-tool-call ceiling per assignment; at most two repair cycles
per failure cause/three overall and two independent review rounds. Historical checks
used subprocess deadlines and cancellation/cleanup rather than unbounded retries.
Zero QA repair/retry cycles were needed. Workflow text is persistent guidance for active
sessions, not a background scheduler, hard sandbox, or permission expansion. Native
deadline/usage limits must be monitored/enforced where tools support them; no token or
spend measurement is claimed here.

## Independently rerun Day 9 baseline

Detached checkout: `.venv/workflow-day9-audit`, exact SHA
`4549520d1222639c57b450658f3fd22ef96953c1`. Current branch was not switched/reset.
Used the existing Python **3.12.8** executable by absolute path, with command working
directory set to that detached checkout and `PYTHONPATH` explicitly set to its `src`.
Verified both `mentoros_ai` and `agent.service` imports resolve to that checkout,
and its `TutoringAgentService` has no Day 10 `adapt` method. The installed Day 10 wheel
therefore did not accidentally serve as the historical code under test.

Commands below mean the existing environment's absolute Python executable invoked from
the isolated Day 9 root. They were executed, not copied from the old report.

| Actual check | Observed result |
|---|---|
| `python -m pytest -q` | **316 passed in 40.28s, zero failures/skips** |
| `python -m ruff check src tests scripts` | Passed |
| `python -m mypy src/mentoros_ai` | Passed; 51 files |
| `python -m pip check` | Passed in the reused environment; no fresh-install claim |
| `python scripts/demo_ai.py` | Passed; fake-model teaching and explicit synthetic .400-to-.600 evidence |
| `python scripts/smoke_server.py` | Passed; real Uvicorn loopback HTTP, spawned SymPy, mastery/confirmation, and offline generation fallback |
| `python scripts/export_contracts.py` | Passed in isolated checkout |
| `git diff --exit-code -- docs/openapi.json docs/examples` | Passed; zero historical artifact drift |
| OpenAPI 3.1 specification validation | Passed |
| SQLAlchemy/Alembic/asyncpg/psycopg availability check | None installed |

No live inference, model download, paid provider call, current-milestone code change,
package installation, commit or push was performed. QA output and `audit-summary.json`
remain under the ignored audit checkout only, which has no tracked modifications.
The current Day 10 test results below remain historical; this session reran **Day 9**.

## Configuration acceptance and resumption

- Root guidance: automatic context/milestone discovery; dynamic engineer/QA/evaluation/
  independent reviewer roles; one writer per file; lead integration; bounded execution
  and repair; actual project verification commands; standalone/Java/data/policy/privacy
  invariants; explicit Git and next-milestone authorization gates.
- Existing roadmap: Day 10 checkpoints/acceptance/evidence with completed status retained,
  actual next milestone Day 11 identified, and implementation hold recorded.
- Independent read-only review round 1 found one medium wording conflict: a blanket
  ban on student context in prompts contradicted authorized context-grounded teaching.
  Corrected the guidance to allow only minimal authorized context with the approved
  provider/privacy rules while requiring synthetic routine tests and excluding secrets,
  unauthorized transfers and tracing. One targeted documentation correction; zero QA
  repair retries. Independent round 2 verified the correction and final guidance with
  **no remaining blocking findings**; the two-round review budget is complete.
- Lead checked actual QA logs and exact detached SHA, local Markdown file targets,
  UTF-8 readability, Markdown fences/heading links, and `git diff --check`. Scope check confirmed only root guidance,
  roadmap and progress changed; no product code or dependency changes. No new remote
  CI is claimed for this local configuration.

At the end of that previous session the next action was user-directed authorization.
That historical implementation hold is superseded by the explicit authorization in the
current session above.

# Progress: Day 10 adaptive tutoring (prior verified milestone)

The Day 10 implementation extends the verified Day 9 branch without changing backend
ownership or the original assessment/mastery/confidence algorithms. See
[Day 10 report](day10-report.md), [API contracts](api-contracts.md) and
[Java handoff](backend-handoff.md).

Baseline: clean `feature/day9-personalized-teaching` at
`4549520d1222639c57b450658f3fd22ef96953c1`; **316 passed, 0 failed/skipped in 51.53s**,
Ruff passed and mypy passed on 51 runtime modules. Created
`feature/day10-adaptive-tutoring`. Day 9 remote Actions result independently verified:
https://github.com/MuhammadAhmedAbbasi/MentorOS/actions/runs/46792707779

Implemented unified `/adapt`, the deterministic `adaptive-rules-v1` planner, a scoped
question/assignment/difficulty and author-hint contract, pure learning proposals, and an
explicit versioned synthetic scenario runner. Existing endpoints remain usable. The
hint model is restricted to reviewed approved incremental text; missing context or
solution-like/unapproved output falls back. Java still owns every authoritative write.

## Day 10 verification

All required commands were executed with `.venv/Scripts/python.exe` (Python 3.12).

| Actual check | Result |
|---|---|
| `python -m pytest -q` | **387 passed, zero failures/skips in 46.69s** |
| Focused Day 10 tests | **71 passed**; all Day 9 tests remain active |
| `python -m ruff check src tests scripts` | Passed |
| `python -m mypy src/mentoros_ai scripts` | Passed; 60 source/script files (56 runtime modules) |
| `python -m pip check` | Passed |
| `python scripts/demo_ai.py` | Passed; prior demonstration retained |
| `python scripts/demo_adaptive.py` | Passed; five API turns, explicit simulated snapshots, .400/.600 support and .240 final proposed score |
| `python scripts/smoke_server.py` | Passed; real Uvicorn HTTP includes `/adapt` and spawned SymPy, plus existing endpoints and generation fallback |
| `python scripts/export_contracts.py` | Passed; OpenAPI and synthetic JSON examples regenerated |
| Original policy AST comparison against Day 9 | Passed; parser/worker/evaluator, mastery calculation/service, confidence/evidence, strategy and LLM helpers unchanged |
| Dependency import boundary | Passed; no SQLAlchemy, Alembic, asyncpg or psycopg installed |
| Optional live `demo_adaptive.py --live` | Passed with explicit `LLM_MODEL=qwen2.5:3b`, timeout 30s, retries 0; explanation and worked example both `generated`; final simulated score .240 |

A fresh Day 10 wheel was built with `pip wheel --no-deps --wheel-dir dist .` and
force-installed. Runtime import location was verified as `site-packages`; package
dependency checks passed. The full suite was then rerun against that installed wheel: **387 passed, zero skips in 52.18s**.
No live model is required for tests or CI. Optional live inference demonstrates two
responses, not general teaching accuracy, semantic safety or production reliability.
Docker was not rebuilt in this milestone.

The new endpoint returns uncommitted proposals only. An inline snapshot is not certified
fresh; Java must enforce version/replay/transaction rules. Exact approved author hints
restrict active-exercise generation but still need author review. No automatic
misconception resolution was invented. Day 11 has not been started.

Day 10 implementation commit `ce3536fa79ac5a057224d9af5558172e9ec769d0` was pushed and
its GitHub Actions run was independently verified **completed/success**, including
pytest, both demos, HTTP smoke, OpenAPI artifact drift and ORM independence:
https://github.com/MuhammadAhmedAbbasi/MentorOS/actions/runs/46796344727
The subsequent documentation-only verification record does not change the implementation.

## Day 9 historical verification record

The following section records the preceding milestone and its original checks. Its
active-exercise hint limitation is superseded by the Day 10 trusted hint contract above.

# Day 9 personalized teaching

## Branch and baseline

- Starting branch was `refactor/standalone-ai-service` at reviewed commit
  `18fe66cc30d7b5a65afb386e6a6f2cc2537f9b91`, clean before work.
- Created `feature/day9-personalized-teaching`; Day 8 feature history remains unchanged.
- Current baseline before Day 9 edits: **293 passed, zero failures/skips in 39.71s**;
  Ruff and mypy passed across 46 source files.
- Day 8 source remains recoverable at `archive/day8-integrated-8d08703`.

## Implementation

- Extended the existing LangGraph with `generate_teaching_response`, after deterministic
  `select_action`. `/decide` remains decision-only. `/generate` runs the same graph.
  Explicit answer routing remains assessment-only; no answer-feedback LLM path was added.
- Added versioned `TeachingContent` with kind, bounded text, topic, generated/fallback/
  unavailable status, configured model, prompt version and explicit fallback reason.
- Added system/action prompts. Only scoped mastery, weak prerequisites, bounded recent
  chat, current student question and evidence-gated pattern labels are projected. Learner
  text is quoted as untrusted input. IDs, service credentials, events, exercise keys and
  reference expressions are excluded.
- Reused `get_chat_model` and `invoke_chat_model`; no new provider. Timeouts/retries are
  bounded and cancellation propagates. Empty, non-text, malformed, replacement-character
  or >4,000-character output gets a labeled fallback. Provider errors do not expose their
  exception text or prompt. Deterministic endpoints never create a model call.
- Hints for active exercises safely request the trusted exercise question because the
  current context contract only supplies an exercise ID. Practice is labeled ungraded and
  never becomes an authoritative assignment. Unsupported/missing context has a typed
  unavailable response.
- Added safe authored topic facts for fractions/distribution to guide the LLM. Generated
  math prose is still not formally proven by SymPy; only existing trusted assessment
  results are verified mathematical evidence.
- `/internal/v1/tutoring/generate` is implemented, authenticated and documented in the
  regenerated OpenAPI. Added sample request/response. `/decide` response remains compatible.
- Demo now exercises fake-model generation and the real assessment/mastery/misconception
  proposal flow. No persistence is claimed.

## Verification status

Final verification was run in the installed standalone Python 3.12 environment.

| Executed check | Result |
|---|---|
| `python -m pytest -q` against the installed wheel | **316 passed, 0 failed, 0 skipped in 39.75s** |
| Generation tests | **23 passed**, including all actions, prompt context, injection strings, private key omission, failure/timeout/cancellation, student isolation, API auth, and answer path |
| Ruff (`src tests scripts`) | Passed |
| mypy (`src/mentoros_ai scripts`) | Passed; 54 files |
| `python -m pip check` | Passed; no broken requirements |
| No ORM dependency import check | Passed; SQLAlchemy, Alembic, asyncpg, psycopg absent |
| OpenAPI 3.1 validation | Passed; regenerated artifact matches exporter |
| Demo with injected fake LLM | Passed; generated typed explanation and two-exercise .400 -> .600 adaptation |
| Live Ollama model discovery | `qwen3.5:9b`, `qwen3.5:4b`, `qwen2.5:3b`, and others listed by local Ollama |
| Live `qwen3.5:9b` inference | **Not available**: Ollama returned 500, ?unable to load model? for its local blob |
| Live `qwen2.5:3b` inference via service and authenticated `/generate` route | Passed; returned a typed generated explanation using synthetic fractions context |
| Normal tests / CI | Fake chat models only; no live Ollama dependency |

The successful live call produced `generation_status: generated`, model `qwen2.5:3b`,
and prompt version `day9-teaching-v1`. The call was also exercised through the
authenticated `/internal/v1/tutoring/generate` route. This verifies one local inference,
not general mathematical accuracy, latency under load or production reliability. The configured
`qwen3.5:9b` model is installed but currently cannot load in the user's Ollama runtime.

## Known limits and Day 10

- No trusted exercise question is available in context, so active-exercise hints return
  safe fallback content. Backend must add an authorized question-text contract before
  exercise-specific hinting is enabled.
- LLM-generated mathematical prose is not formally checked. Trusted authored exercises
  and correctness remain with the existing restricted parser/evaluator. Day 11 should
  add golden correctness/relevance, leakage and injection evaluations.
- Practice prompts are ungraded and are not assigned/stored. Generated content and chat
  are not persisted. A backend must store messages/decisions only after its own commit.
- Only two authored misconception patterns exist. Confirmation remains heuristic and
  response-pattern evidence, not a diagnosis.
- Post-Day-9 wheel build and force reinstall passed; the complete test suite ran against
  the installed `site-packages` wheel.
- Docker build was not rerun; Docker Hub base-image authentication was unavailable during
  the preceding extraction verification.
- No remote CI result is claimed for this unpublished Day 9 branch. Verify GitHub Actions
  after publication.

Day 9 keeps the Day 8 standalone boundaries and is ready for Day 10 adaptive integration.
Day 10 has not been started.
