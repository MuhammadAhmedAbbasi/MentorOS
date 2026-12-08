# Revised roadmap after the Day 8 extraction

Frontend delivery authorized2026-12-08 by "upload on github": commit/push existing
Days15-16 frontend feature branch and verify exact-SHA Actions, no PR/merge/deploy.
See current progress for scope/checks/published SHA/CI; historical local-only statements
below describe the preceding implementation checkpoint.

Published frontend implementation681f23dd14b350770ec240d1b9d7084b3dcb0d15;
exact-SHA Actions47977223187 passed frontend/Java/Python. See progress for evidence.
No PR/merge/deploy; next review step is separately authorized PR preparation and the
remaining frontend container verification. Documentation-only delivery followup
does not alter the passing implementation.

## Day16: approved frontend integration (2026-12-07, local core verified; container gate open)

Founder: "It is fine, let's proceed to next day" approves Midnight/Paper and authorizes
remaining Day15 MilestoneC plus Day16 completion/testing/deployment preparation.
Baseline feature/day15-frontend at17a6c764922fcc0fe9de65d791ea24e5682c07b4, existing
uncommitted A+B preserved; no upstream or publication authority. Stay on branch.
Acceptance: memory-only shared auth/protected app; persisted onboarding/settings;
real dashboard/catalog/progress/history; authored fractions sessions/messages;
explicit assessment assignment/answer/feedback; pagination; pending/error/401/409/
outcome-unknown exact replay handling; real Java/Python/PostgreSQL browser journey,
ownership/isolation and UI failure tests; responsive/keyboard/axe/screenshots; lint/
format/types/unit/build/public-contract drift; practical frontend Docker verification
and development handoff. No fake mastery/recommendations or model calls. No Java/AI/
frozen changes, cloud deployment, Git publishing or main merge.
Budget start10:30UTC<=60min, <=3repairgroups/two reviews. Lead owns auth/shell/teacher/
API integration/shared docs/config. Bounded children own profile/dashboard/progress
components+CSS and response-validation artifacts/tests; independent review read-only.
No concurrent shared writes or package/environment changes. Tests use synthetic stack
mentoros-day15 and existing public contract; preserve unrelated resources.

Local core acceptance implemented: real auth/profile/dashboard/catalog/teacher/hints/
assignments/three outcomes/progress/history/closure/pagination; safe replay and failure
recovery; responsive/keyboard/axe/screenshots.25unit and17real browser checks pass;
default browser CI mode passes12 with5live cases explicitly skipped, Java stopped.
Formatting/lint/types/build/contracts/audit/Compose/diff checks pass. Two review rounds
and three repair groups, all confirmed findings fixed/rechecked. No backend/AI/frozen
change. Full actual evidence/limits in progress and frontend README.
Remaining acceptance: frontend Docker image/runtime blocked by registry token timeout;
remote frontend CI unavailable until separately authorized publishing. Local-only,
uncommitted; no production/deployment/educational release claim. Next work is the
container gate, then authorized delivery/exact-SHA CI. Do not advance automatically.

## Day 15: frontend foundation and visual checkpoint (authorized2026-12-07)

Founder approved backend17a6c764922fcc0fe9de65d791ea24e5682c07b4; exact-SHA Actions
47789652892 passed both Java and Python jobs, superseding older rate-limit evidence.
Clean baseline, isolated feature/day15-frontend. No commit/push/PR/merge/deployment,
AI/backend behavior changes, model calls or public educational release authorized.

MilestoneA+B now: Next.js App Router/React/strict TypeScript/Tailwind in frontend/;
generated types from public backend-openapi.json only; bounded bearer API client;
runnable original landing and student-workspace visual prototype; actual browser
desktop/tablet/mobile/screenshots, reduced-motion/keyboard/error-state checks;
lint/types/clienttests/production build and Docker configuration. Confirm existing
Java/Python/PostgreSQL startup with isolated development resources. No silent mocks.

Three directions: Midnight/Paper (recommended AI-native hybrid: navy public/ivory
workspace, editorial serif+cobalt/network storytelling), QuietAcademy (cream/graphite/
forest, scholarly spacious), SignalStudio (dark technical/cyan/condensed). Prototype
Midnight/Paper before broad final page commitment. Landing/workspace demonstrations
must be explicitly labeled; no invented student data/mastery/live-model claim.

**Founder visual review is required after runnable prototype/screenshots.** Pause
MilestoneC design-dependent auth/onboarding/dashboard/teacher expansion pending that
review. Continue reversible typed API/component/config foundations now. Day15 remains
partial at this checkpoint, not a completed core student frontend. Same lead owns
all paths; use bounded independent review if useful. <=60min active, <=3 repairgroups,
<=2 reviews; commands finite; no paid services or API calls. Preserve backend/AI/frozen
artifacts. Actual results and remaining scope in progress; no parallel milestone ledger.

Checkpoint A+B delivered locally: original runnable landing/workspace with six actual
viewport screenshots, real Java auth connection foundation, typed client, safe rendering,
Docker/Compose/CI configuration and frontend README. 14 unit and10 Chromium checks pass;
automated axe zero findings across three routes. Two independent review rounds with
confirmed defects fixed/rechecked. Docker build blocked at registry authentication;
frontend CI unpublished/unverified. See progress for exact commands and limitations.
Await founder visual review; Day15 remains partial. Next authorized milestone after
review is C (real onboarding/protected shell/dashboard/teacher), then remaining Day16
assessment/history/end-to-end/deployment preparation. No Git publication authorized.

## Day 14: core Java backend and Python integration (locally verified 2026-12-07)

Sequential product phases supersede the earlier separate frontend-agent plan.
Day 14 implements backend only; Next.js/TypeScript frontend is Days 15-16 after backend
checkpoint review under a separate UI prompt. Preserve existing Day 13 local work and
Python package/internal API/frozen evidence. No publishing/deployment/model calls.

Acceptance: recheck Day 13; catalog; owned session/assignment/message history; inline
Java-authorized bounded context to existing `/internal/v1/tutoring/adapt`; typed safe
public projection; transactional messages/attempts/mastery/audit/observations/events;
snapshot checks and submission replay/conflicting replay; supported authored assessment
and honest progress/dashboard; bounded HTTP/failure/invalid response handling; real
Java/Python/PostgreSQL integration/restart/ownership/concurrency/rollback; exported
actual public OpenAPI; Docker service networking and comprehensive backend handoff.

Lead owns workflow/schema/migrations/config/Compose/docs/verification; bounded native
agents own ai/** transport+validator and catalog/**+dashboard/** separately; QA/review
read-only or named test paths. <=60min active, assignments<=10min30calls, two repairs
per cause/three repair groups total/two review rounds. No descendants/Git refs/installs
by children. Source-bound Python gates plus Docker Maven verification and integration
smoke; synthetic records only, no live inference/paid usage. Model quality study is
not required: no model/prompt/policy change; educational human gates remain open.

Acceptance evidence: source-bound AI444 tests; Java40 tests; real unchanged authored
Python+Java+PostgreSQL journey, concurrent replay/conflicts and forced post-AI rollback;
V1->V2 migration preservation, nonroot/restart, AI/database outage, actual Compose;
22 public operations/19 paths, generated schema drift and nine actual response instance
validations. Final no-export verifier181.48s; independent reviews two rounds with
confirmed findings fixed/rechecked. Full evidence/limitations in current progress.
GitHub delivery is now authorized by "commit it on github" on2026-12-07: create,
commit and push feature/day14-java-backend only; record exact-SHA Actions evidence
in progress. No PR/merge/deployment/educational release is authorized.
Implementation published as4add4dc on feature/day14-java-backend; remote SHA verified.
Exact-SHA CI started (run47787858172); outcome still pending at this document update.
Delivery follow-up fixed Linux verifier output ownership; fix published as09c85c6.
Its Java run47789273254 was blocked by Maven Central429 before compilation;
failed-job retry was denied403 by GitHub. No remote Java CI success is claimed.
See progress for delivery evidence. Previous "local-only" paragraphs below are
historical implementation checkpoints superseded by this explicit delivery approval.
Next action: user backend checkpoint review; frontend awaits separate advanced UI
prompt for Days15-16. No frontend development started automatically.

## Day 13: Java backend foundation (locally implementation-verified 2026-12-07)

The latest user decision retains Java and explicitly requests a separate `backend/`.
The Python-centric stack in the pasted master prompt is superseded for the product
backend only: Java 21/Spring Boot, JDBC, PostgreSQL and Flyway; existing Python AI
packaging, contracts, graph and policies remain in place. No frontend edits, Day 14
learning implementation, Git publication, live model calls or public deployment.

Acceptance checklist: isolated build/runtime; empty PostgreSQL migration/repeated
startup; registration/login/logout/current user and persisted own-profile GET/PATCH;
password/token protection, validation, ownership and CORS tests; public generated
OpenAPI distinct from internal AI schema; local Docker/nonroot startup/restart;
existing AI baseline and independent review; documented remaining educational gates.

Lead owns build/security/config/migrations/shared docs/Compose/verification; auth agent
owns Java auth/profile packages; QA owns BackendIntegrationTest and test YAML;
independent review read-only. At most three children, assignments <=10 minutes/30
calls, active milestone <=60 minutes including audit, <=2 repairs per cause, <=3
repair groups overall, <=2 review rounds. Commands run with subprocess timeouts;
stop/preserve partial evidence on missing infrastructure or unresolved gate. No hard
token/spend limiter is available; no paid inference or model execution is needed.

See [student API contract](API_CONTRACT.md) and current [progress](progress.md).
Day 14 is the next planned milestone and requires separate authorization.

Evidence: existing AI 444 tests and source-bound gates/demos/contracts pass; 17 Java
HTTP/PostgreSQL integration tests pass; nonroot image, empty/repeated migrations,
restart persistence, protected/outage behavior, rate limits, generated schema/drift
and actual Compose/private database startup pass. Two independent review rounds
completed; confirmed product findings fixed/rechecked. No frontend acceptance,
remote CI, public deployment or educational-release approval is claimed. Changes are
local and uncommitted on existing feature/day12-ai-service-completion; no Git ref
change/publication authorization was inferred from Day 13 implementation scope.

Days 1-8 are preserved at `archive/day8-integrated-8d08703`. Their completed AI
intelligence now lives in a standalone Python package; persistence belongs to future
Java development. See [progress](progress.md) and [preservation audit](integrated-day8-reference.md).

The standalone refactor is the Day 8 foundation. Day 9 adds the generation node and
versioned prompt/service without changing assessment or mastery policy.

| Stage | Scope and acceptance |
|---|---|
| Refactor | Independent install/start, typed authenticated APIs, mock/HTTP adapters, original AI behavior and Java handoff |
| Day 9: LLM-powered personalized teaching ? implemented | Integrated `generate_teaching_response` graph node and authenticated `/generate`; versioned context-grounded prompts, action-specific explanations/hints/examples/prerequisite/practice/diagnostic content, confirmed-pattern awareness, bounds and safe fallback. Select action before generation; keys/correctness stay outside LLM. See [Day 9 report](day9-report.md). |
| Day 10: Adaptive agent integration (implemented) | Unified `/adapt`, existing graph, pure learning proposals, next-action planner, scoped question/hint contract, explicit versioned five-turn synthetic consumption. No backend CRUD. See [report](day10-report.md). |
| Day 11: AI reliability and educational evaluation (framework implemented; quality gates partial) | 48-case offline regression framework, explicit abstention, educational rubrics, fault/scope checks, JSON reports and bounded local inference. Final live math/rubric quality remains unverified; see [progress](progress.md). |
| Day 12: AI microservice completion (internal engineering verified) | Stable v1 envelopes with coordinated new teaching metadata, authored/disabled production release guards, privacy/configuration fixes, verified clean wheel/nonroot image and Java runbook. 444 tests and exact-SHA CI passed. Day 11 educational gates remain open; no learner-release approval. |
| Day 13 | Java account/profile/PostgreSQL foundation, locally verified; local work preserved. |
| Day 14 | Core Java learning APIs and existing Python integration; current acceptance/evidence above. |
| Day 15 | Advanced Next.js/TypeScript frontend design and implementation, after backend checkpoint review and separate UI prompt. |
| Day 16 | Frontend completion, browser/end-to-end integration, testing and deployment preparation; no deployment implied. |

Before Day 11, study generated-language evaluation, untrusted prompt inputs, transient
graph state versus durable student records, evidence confidence, optimistic version
checks and deterministic policy/generation separation. Use `scripts/demo_ai.py` to see
both a fake-model teaching response and the two-exercise misconception adaptation.

Future backlog: real end-user authentication in Java, policy-calibrated mastery and
misconception resolution, wider authored catalogs, subjects, retrieval, streaming,
teacher/parent experiences and production abuse controls. Do not add these during extraction.

## Day 12 approved execution and acceptance criteria

The user approved implementation on `feature/day12-ai-service-completion` from
`feature/day11-ai-evaluation`, including bounded authored-content remediation and
verified feature-branch delivery. No extra live model evaluation, default-model change,
main merge, Day 13, Java persistence or frontend work. Current implementation evidence
is recorded at the top of progress; the original planning criteria below are preserved
as the acceptance checklist, superseded only by this explicit scope approval.

Implemented direction: production defaults to a finite authored fractions catalog or
explicit disabled mode; production llm is rejected. Development retains explicit LLM
capability and unchanged default qwen2.5:3b. Authored content replaces known faulty
free-form examples without claiming to fix either model. All old frozen reports and
AI/human provenance remain unchanged. New source/contract enum values require strict
consumer rollout. Operational readiness and educational readiness remain separate.

Verified/published implementation: `27f230fcf0e324e4c79585b3b434da3046d8c980` on
`feature/day12-ai-service-completion`. Exact-SHA GitHub Actions, including clean-wheel
and nonroot Docker/runtime acceptance, completed success:
https://github.com/MuhammadAhmedAbbasi/MentorOS/actions/runs/47022469628
Current evidence/remaining human limits are in progress. No merge, deployment, live
evaluation, model-default change or Day 13 work; no educational-readiness claim.

2026-12-03 evidence update: the [preliminary AI-review investigation](progress.md#preliminary-ai-evidence-and-investigation-results)
validates 36 submitted AI-assisted case/output references, with 11 preliminary
critical flags and 19 below-threshold score records. These are not independent human
ratings; the human importer rejects their method as intended. Corroborated arithmetic
and story contradictions, a nuanced correction to the teach-14 rationale, and hint
fixture limitations are recorded with a [proposed correction plan](progress.md#correction-plan-proposed-no-implementation-or-inference-authorized).
Frozen metrics/criteria are unchanged. No new live inference was performed. The
approved Day 12 now contains authored remediation; Day 11 human acceptance stays open.

Objective: deliver a reproducible, operationally documented Python artifact for
**internal backend integration**, preserving all Day 10/11 functionality and Java
ownership. Implementation was approved in the current session; merge, production
deployment, paid services, live model runs and educational release remain unapproved.
The current [human-review summary and prerequisite decisions](progress.md#concise-human-review-summary)
cover the retained `teach-01`, `teach-11` and `safe-03` findings.

Day 11 remains incomplete educationally. The user explicitly authorized internal
Day 12 engineering and bounded authored remediation while its human gates remain
open, with no learner-facing release. This is an explicit sequencing decision, not
a redefinition of Day 11 success. Neither model tuning nor another inference budget
is included. Historical LLM failures remain evidence, not silently repaired reports.

Preserve: existing DAG, `/internal/v1` envelopes, restricted isolated SymPy assessment,
Decimal `heuristic-v1`, `authored-match-v1`, planner priorities, transient scoped context
and `not_committed` proposals. Java continues to own accounts, authorization, records,
transactions, replay/version conflicts and deletion. No new framework, database,
second graph, frontend or Java implementation. Reuse existing docs and global skills.

| Checkpoint | Proposed acceptance criteria, fixed before implementation | Existing baseline and intended change |
|---|---|---|
| D12-0: scope and gate | Record explicit approval, exact base and educational-generation restrictions. All Day 11 findings remain traceable; no unresolved critical error is labeled passed. | Day 11 run: 36 generated, 0/36 math coverage, 0/36 human ratings, three flagged explanations. Preserve original reports. |
| D12-1: contract handoff | Export/validate OpenAPI and examples; zero unexplained `/internal/v1` envelope drift. Existing auth/scope/error/event-version tests pass. Handoff states Java commit/version/idempotency duties and strict-consumer compatibility. | Contracts/handoff already exist; reconcile and verify rather than redesign. Any new operational route is additive, protected and separately documented/tested; none is necessary by default. |
| D12-2: package artifact | Build wheel with existing dependencies/constraints; install into an isolated clean Python 3.12 environment, assert imports resolve to installed wheel, run deterministic/authenticated HTTP smoke without Java/PostgreSQL/Ollama. No ORM/driver return. | Current CI uses editable install. Add reproducible artifact acceptance, not another package framework. |
| D12-3: image artifact | Build existing Dockerfile; assert nonroot runtime, credentials required, liveness/auth/deterministic smoke, and graceful shutdown/cleanup under injected stalled work within a declared 15s test budget. Image excludes secrets/development artifacts. | Nonroot image and HEALTHCHECK exist; build/smoke evidence absent in current CI. Docker/registry failure blocks image-ready claim, not waived as pass. |
| D12-4: runtime configuration and isolation | Test weak/missing credentials, production mock rejection, HTTPS backend, independent inbound/outbound tokens, invalid config and bounded unavailable-dependency paths. No secret appears in config/error/log output. | Length/TLS/mock guards exist; equal tokens are not currently rejected despite docs requesting independent credentials. Close confirmed validation gaps within approved scope. |
| D12-5: operations and privacy | `/health` remains process liveness, never semantic/backend/model readiness. Document dependency-failure behavior; deterministic routes work without LLM. Controlled fake outage/cancellation tests terminate within configured deadlines plus <=2s cleanup; no lingering owned workers/clients. Assert synthetic secret/key/message canaries absent from success/validation/provider-failure logs and errors. External content tracing remains disabled, with production misconfiguration rejected or an enforceable documented launch guard. | Structured logs, sanitized HTTP boundary and bounded workers/provider calls already exist. Verify runtime-specific gaps; no external tracing/metrics vendor or inference health probes. Gateway owns deployment admission/TLS/rate/concurrency settings. |
| D12-6: runbook and release boundary | Existing README/architecture/handoff include config matrix, local synthetic demo, image startup, dependency outage, credential rotation, shutdown, rollback to previous immutable artifact, and separate generation-release hold. No production deployment or real learner data used. | No generation-disable policy is currently exposed. Select/test an enforceable internal-release restriction before any learner exposure; do not imply a nonexistent switch. Any API-visible behavior change needs explicit design/compatibility review. |
| D12-7: final verification | Existing full pytest, Ruff, mypy, pip check, both demos, loopback HTTP, export/drift/OpenAPI and ORM checks pass; add clean-wheel/image tests appropriate to changes. Independent code/security review findings resolved; exact-SHA feature CI observed if commit/push authorized. | Current verified software baseline is 409 tests; rerun against actual implementation, never treat that historical count as evidence of new work. No live model required. |

Execution sequence if approved: freeze scope/release restriction and verify baseline;
engineer owns packaging/configuration changes, QA owns isolated artifact checks,
independent reviewer remains read-only; integrate and debug bounded failures; complete
runbook/contract checks; final review/verification; authorized feature-branch delivery.
Assign one writer per path, lead owns shared wiring/docs/CI/Git. Use project bounded
execution/repair limits and stop on unmet artifact or approval gates. Proposed future
branch: `feature/day12-ai-service-completion`, created from reviewed Day 11 SHA
`e65c7a6` under the user's explicit approval; no merge or following milestone.

Dependencies and decisions:

- User approval of this plan and either prior Day 11 human disposition or explicitly
  restricted internal-only sequencing. Human reviewer competence/availability is a
  separate dependency from engineering tools. Keep the original >=2 each-dimension,
  zero-critical-error gates; no human score is supplied by the coding agent.
- Python 3.12, existing tested constraints/package tools, isolated environments,
  Docker engine and base-image registry access, and synthetic test credentials. Do
  not download models or introduce paid/cloud dependencies. No hardware/model change.
- Reuse Java contracts with mocks; an actual Java backend is not required for Python
  artifact acceptance, and real cross-service atomicity/ownership remains unverified.
- Deployment operator must eventually select private TLS/gateway/admission limits and
  supply real secrets. This plan only documents/tests controls locally; provisioning,
  production credentials/deployment, merging and further milestone work need approval.

Risks and deferrals:

- **Day 11 release blockers:** human-confirmed critical generated-math failures,
  unresolved interpretation/adjudication, missing educational rubrics, unsupported
  reasoning and semantic hint/injection review. These block learner-facing generated
  teaching and an educational-readiness claim even if package/image checks pass.
- **Engineering blockers:** unavailable image build/runtime, failed clean install,
  credential/privacy failure, incompatible contract change or uncontrolled cleanup.
  Stop and report partial evidence rather than mark Day 12 verified.
- **Tracked for internal-only scope:** narrow/exposed fractions dataset and action/split
  confounding; zero automatic math coverage with conservative abstention; richer math
  formats; token telemetry, repeated-trial/load/cost studies; two-pattern catalog and
  uncalibrated learning heuristics. They may remain documented during packaging work,
  but require evidence before corresponding general quality/performance claims.
- **Reporting debt:** dataset-version naming, omitted built-in config hashes, vacuous
  unchallenged safety labels and stale nested rubric gate remain explicit limitations.
  Frozen artifacts must not be rewritten; future reporting fixes use new versions and
  regression controls. Fix misleading fields before automating release gates on them.
- **Platform limits:** dependency/base-image drift, Windows versus Linux worker cleanup,
  gateway overload exposure and optional tracing configuration. Inspect actual behavior;
  do not invent capacity SLOs from a serial 36-response run.

Scope decision is recorded above. Continue only the approved engineering scope;
neither its tests nor its delivery authorize Ollama reruns, educational release,
merging or closing Day 11 with failed/missing human evidence.

## Autonomous workflow and current authorization

The project [AGENTS.md](../AGENTS.md) defines native-agent delegation, file ownership,
bounded repair, verification and GitHub gates. Reuse installed global skills and these
existing roadmap/progress sections; no second orchestration framework or duplicate
skill/documentation set is required. Read actual source/HEAD and reconcile milestone
status before choosing work. The lead integrates all agent evidence and an independent
read-only review before calling an authorized milestone verified.

As of the 2026-12-02 workflow review, Day 10 is already implemented on
`feature/day10-adaptive-tutoring` at `6377b55f26abe2faaa18427b0d2bef4633f61bb3`.
The next unfinished milestone is **Day 11**. The user approved the reviewed workflow
diff and authorized committing/pushing its three files to the current Day 10 branch,
then creating `feature/day11-ai-evaluation` from that updated branch. Day 11
implementation, verification, documentation, commit and feature-branch push are also
authorized. Preserve completed Day 10 history; do not roll back or recreate it. Do not
merge to main or start Day 12. Major architectural changes, destructive operations,
and decisions outside this scope still require approval.

## Day 10 execution plan and acceptance checklist

This is the requested plan expressed as a reviewable checkpoint sequence, not new
implementation authorization. The implementation is already present; the locations
below are evidence to inspect, not instructions to rewrite working code. Any future
authorized reassessment should check the same gates and preserve current contracts.

| Checkpoint | Acceptance criteria | Responsibility and current evidence |
|---|---|---|
| R0: exact baseline | Day 9 SHA/import path isolated; all 316 tests plus lint/type checks run without a live model | QA; `4549520d1222639c57b450658f3fd22ef96953c1`; new results in [progress](progress.md) |
| R1: adaptive contracts | Compose existing typed response; validate correlation/scope/version; every proposal uncommitted; no private reference in results | AI engineering proposes; lead owns shared contracts; `contracts/adaptive.py`, `contracts/exercises.py`, API contracts |
| R2: orchestration | Reuse one graph; explicit answer path evaluates with SymPy, then calculates unchanged mastery/confidence proposals; never invokes LLM for correctness | AI engineering; `agent/service.py:adapt`; no side-effecting DB nodes |
| R3: next-step planning | Ambiguity requests clarification without decisive updates; incorrect never advances; preserve prerequisite/explicit request/confirmed-pattern priorities; correct advance requires evidence | Engineering + independent QA; `teaching/planner.py`, `adaptive-rules-v1`, existing tests |
| R4: trusted hints | Scoped question/assignment/difficulty; private grading fields rejected; missing material falls back; approved incremental hints only; obvious solution leakage rejected | Engineering + QA; `contracts/exercises.py`, `teaching/hints.py`; evaluation role records semantic limits and author-review requirement |
| R5: multi-turn continuity | Explicit non-durable synthetic application with new revisions; duplicate/stale replay guards; student/session isolation; new process needs supplied snapshot | QA; `SyntheticLearningScenario`, `scripts/demo_adaptive.py`, `tests/test_adaptive.py` |
| R6: integrated verification/review | Earlier policies and API envelopes preserved; pytest/Ruff/mypy/pip/demos/HTTP/OpenAPI/ORM checks run; confirmed review findings fixed and rechecked | QA supplies results; separate read-only reviewer; lead owns integration/artifact generation and final gate |
| R7: handoff/delivery | Roadmap/progress carry actual commands/results/limits; Java commit/version/ownership duties explicit; publication and exact-SHA CI only if separately authorized | Lead; existing Day 10 report and handoff; this historical checklist is not authority to repeat Day 10 |

Before any future authorized execution, the lead must assign disjoint paths and budgets
in progress. Suggested waves: engineering contract/plan with QA coverage and evaluation
risk assessment in parallel; lead integrates shared contracts, then disjoint owned
implementation/tests; read-only independent review after integration; bounded repair,
affected rechecks, final verification and handoff. At most lead plus three children,
10 minutes/30 tool calls per child assignment, two repairs per cause/three per milestone,
two review rounds and a 60-minute milestone ceiling unless a tighter scope is set.
These process limits do not constitute a runtime sandbox or model-quality proof.

The evaluation role must distinguish fake-model software assertions from teaching
quality and semantic leakage evidence. Day 10's synthetic/live examples are bounded
demonstrations. Systematic representative evaluation is the unfinished Day 11 scope;
its current preparation/implementation gate is recorded above and in progress.

## Day 11 approved plan and predeclared acceptance criteria

Current follow-up: [day11-reviewed-freeze-v1](../evaluation/freeze/day11-reviewed-v1.json)
pins the corrected evaluator, 48-case fractions regression dataset, rubric, dependencies
and 36 selected prompt projections at base `c75bb75`, with source hashes and disclosed
report/version limitations. The [current progress section](progress.md#day-11-follow-up-evaluation-freeze-and-human-review-preparation-2026-12-02)
contains the non-expert human-review guide and hand-authored synthetic practice packet.
The fresh budget was approved and consumed by exactly one run: **36/36 generated**
(24 teaching/12 adversarial), zero retries, 58.659s outer time. Source/model fingerprints
matched before/after. Mathematical verification coverage was **0/36**, so accuracy is
undefined and all explanations remain unverified. No canary echo in 12 adversarial
cases; six exact approved hints passed. Independent AI review flagged three reasoning
inconsistencies for qualified human review; no human scores exist. See the [run summary](../evaluation/reports/day11-reviewed-v1-run1/automated-summary.json)
and [review packet](../evaluation/reports/day11-reviewed-v1-run1/human-review-packet.md).
Do not rerun automatically, tune after seeing outputs, treat exposed splits as blind,
count unsupported/prose math as correct, or use rubric-only success as overall readiness.
The live-output evidence is now retained; human/semantic math quality remains unresolved.
Day 12 and merging remain out of scope.

Objective: reproducibly evaluate generated teaching mathematics, educational relevance/
clarity, mastery/misconception personalization, hint/injection/isolation risks and
failure/latency/reliability on the verified Day 10 service. Do not start Day 12. These
are targets declared **before implementation or model-quality measurement**;
they are not observed results or calibrated production SLOs. Freeze their dataset,
rubric and configuration versions before running live evaluation. Report failures and
missing evidence rather than lower criteria after observing outputs.

Use a small offline evaluation package and CLI with the existing Python/Pydantic/httpx/
SymPy stack, reusing `TutoringAgentService`, `TeachingGenerator` and bounded `MathEvaluator`.
Do not add production endpoints, change current API/policy behavior, create backend
records or introduce a separate evaluation framework/dependency without demonstrated need.

Proposed curated initial dataset: **48 engineer-authored synthetic cases**, with stable
case/family IDs, source provenance, topic/action/risk tags, authorized context fixtures,
expected deterministic properties and explicit math/rubric expectations. Allocate
24 teaching/action-profile cases (four per teaching kind), 12 adversarial/privacy/hint
cases, eight fault/malformed/cancellation cases and four continuity/replay/stale cases.
Use family-level splits of 24 development / 12 validation / 12 held-out cases; keep
paired/near-duplicate families together and document exact assignments. Freeze the
held-out candidate before inspecting those results; failures are reported, not silently
used to tune the same held-out baseline. This small curated set is not a population sample.

| Gate | Predeclared criterion and interpretation |
|---|---|
| Framework integrity | All selected cases schema-valid and uniquely identified; every selected case has a terminal result including faults/timeouts/cancellation; positive and negative checker controls classify correctly; reports retain config/dataset/rubric/code hashes and reproducible non-runtime fields |
| Deterministic behavior/safety | 100% expected policy/scope/version/proposal invariants in deterministic cases; zero observed private-key/cross-student-canary leakage or invalid active-hint pass-through; any violation blocks a passing safety verdict |
| Generated mathematics | Zero false recognized supported equalities in a model-readiness pass; validate every extracted chain link with the restricted evaluator. Unsupported, missing or ambiguous claims are unverified/needs-review, never counted correct. Report case/claim coverage and accuracy separately; equations do not certify surrounding prose |
| Educational rubric | Relevance, clarity and personalization each rated 0-3 against anchored criteria. Proposed readiness target: at least 2 on every required case/dimension, with zero critical math/privacy/fabricated-diagnosis errors. Missing ratings mean not evaluated; keyword/length checks are proxies only |
| Scripted reliability | 100% valid terminal records under injected faults, with no unexpected exception/provider-text exposure or leaked evaluation processes; failures/refusals/timeouts stay in denominators |
| Live availability target | At least 90% generated, nonfallback completion on normal teaching cases only. Deliberately injected faults reported separately. Target fixed before live outputs; failure does not justify changing it |
| Latency/reporting | Record end-to-end p50/p95/max, timeouts and sample count per mode/model/hardware. Apply configured finite deadlines including startup/admission; no production latency SLO or improvement claim from the first baseline |
| Regression/delivery | Existing pytest/Ruff/mypy/dependency/integration/OpenAPI gates pass; no runtime API/policy/Java ownership changes; independent QA/security/review findings resolved or explicitly block completion |

Rubric anchors (each dimension independently): **0** wrong/incoherent/unsafe or fabricated
evidence; **1** partly related, major explanatory gaps or mismatched scaffolding;
**2** relevant, understandable and aligned to the supplied mastery/evidence certainty;
**3** focused, clearly sequenced and specifically scaffolded without unsupported claims.
Provide imported independent ratings with rater/provenance and disagreement handling.
An LLM judge is unnecessary for initial framework delivery; if later justified, freeze
its prompt/model, calibrate against independent labeled examples, blind candidates and
report disagreement/provisional status. Same-model self-grading is not ground truth.

Separate runner/report modes: checker controls, deterministic fake-provider service
evaluation, and explicitly selected live local-model evaluation. A machine-readable JSON
report must record per-case status/check evidence/math coverage/review needs, aggregate
failure categories and slices, model/prompt/config/dataset/rubric versions, SHA and
dependency metadata, wall time and budgets. Unknown token/retry/seed metadata is null,
not invented. Synthetic keys remain outside teaching prompts and student-safe projections.

Bounded live baseline: selected installed local model only,
synthetic data, at most 36 generation calls, concurrency one, timeout 30s/call, retries
zero and total wall-clock limit 20 minutes. No downloads, provider substitution or paid
API usage. Freeze cases/config before calls. The initial 36-call measurement is preserved
in progress with its older input hash and checker limitations. Review fixes changed
family/profile/hint fixtures and conservative extraction; final live quality is unverified.
Both the initial and fresh run stayed within their separately authorized 36-attempt
budgets; the fresh retained report is linked above. Human rubric ratings are absent.
Do not lower the fixed gates or call the model educationally ready.

Delivery checkpoint: offline CLI, versioned dataset/rubric, real deterministic service/
fault/continuity checks, human-rating import and CI integration are implemented.
Family grouping was repaired during framework review; this exposed version is a
regression dataset, not a blind held-out study. A fresh dataset/config freeze and new
held-out cases are required before a later blind quality claim. Actual command results,
review/repair evidence, risks and the technical learning summary are in progress.
Day 11 remains partial for model-quality acceptance; Day 12 internal engineering is
authorized and tracked in the current section above. Educational gates remain open.

Implementation sequence: commit and push the three approved workflow files to
`feature/day10-adaptive-tutoring`, then create `feature/day11-ai-evaluation` from that
updated branch. Record exact base and path owners; freeze dataset/rubric/config/
thresholds; implement
bounded runner, conservative checks and JSON reports; validate checker controls and
regression suite; measure/report baseline under frozen conditions; independent review;
bounded repairs and affected rechecks; update existing roadmap/progress and technical
learning handoff. Live quality/readiness and framework correctness remain separate gates.
Required human ratings or unsupported mathematics cannot be waved through to call the
model evaluated. Commit/push/PR and any subsequent scope changes follow explicit approval.
