# MentorOS student frontend

Days 15-16 on `feature/day15-frontend`, based on approved backend
`17a6c764922fcc0fe9de65d791ea24e5682c07b4`. The founder approved Midnight / Paper.
The student application now integrates real Java onboarding, dashboard, authored
teaching, assessments, progress and history. GitHub feature-branch delivery is now
authorized; see root progress for the published SHA and actual CI result.
Container runtime verification remains blocked by Docker Hub connectivity.

## Run locally

Node 24 and npm are required. From `frontend/`:

```powershell
npm ci
Copy-Item .env.example .env.local
npm run build
npm run start
```

Open http://localhost:3000 and http://localhost:3000/preview. `npm run dev` runs
the development server instead. `npm run start` copies public/static assets into
the standalone build, then starts that build. Stop it with Ctrl+C.

| Route                    | Behavior                                                                                                                  |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------- |
| `/`                      | Approved landing page, interactive conceptual learning map; signed-in navigation opens the workspace                      |
| `/preview`               | Clearly labeled Day15 visual demonstration; no API mutations or student records                                           |
| `/sign-in`               | Real Java login and current-user verification; opens `/learn`                                                             |
| `/sign-in?mode=register` | Real Java registration; opens onboarding in `/learn`                                                                      |
| `/learn`                 | Protected student application: onboarding/settings, overview, teacher, subjects, assessments, progress, paginated history |

The real application uses Java data exclusively. New accounts receive useful empty
states. Teaching is authored fractions content, visibly labeled; it is not unrestricted
live model generation. Arithmetic and basic algebra offer deterministic assessment.
There are three topics and six authored exercises (3 fractions, 1 arithmetic, 2 algebra).
`/preview` remains isolated prepared illustration, never a fallback for an API failure.

## Visual direction

Three directions were considered before implementation:

| Direction                                | Personality and visual system                                                                                                                                      | Hero and motion                                                                                                             |
| ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------- |
| Midnight / Paper (approved, implemented) | Original navy technology identity; warm ivory study space; Instrument Serif editorial headings, DM Sans controls; restrained cobalt; precise three-panel workspace | Connected context/teaching/practice/history diagram; equation and equal-part visualization; subtle reveal/hover transitions |
| Quiet Academy                            | Scholarly and welcoming; cream, graphite, forest; literary serif with spacious notebook layouts                                                                    | Annotated learning page; quiet page and line transitions                                                                    |
| Signal Studio                            | Technical and energetic; dark graphite, cyan, condensed sans; denser instrument-style layouts                                                                      | Structured learning signal diagram; crisp node transitions                                                                  |

Midnight / Paper connects a distinctive public brand to a calm learning workspace.
Self-hosted fonts include their OFL licenses. No external font service, stock photo,
fabricated statistic, testimonial, or live-model response is used. Reduced-motion
preferences disable animation. Screenshots are actual Chromium captures at desktop
1440×1000, tablet 820×1180 and mobile 390×844, under `artifacts/`. Actual application screenshots are `live-{teacher,dashboard}-{desktop,mobile}.png`; they show synthetic accounts and genuinely saved records.

## Public API and authentication

Only `../docs/backend-openapi.json` generates `src/types/api.d.ts`. Never use the
internal Python specification. `src/services/api.ts` centralizes the 20 student operations; generated runtime schemas also cover the two public health/readiness operations. The browser calls Java directly using the public origin configured by
`NEXT_PUBLIC_API_BASE_URL` (default http://localhost:8000).

Java must allow the exact frontend origin in `FRONTEND_ORIGINS`. `localhost` and
`127.0.0.1` are different origins. Browser URLs cannot use Docker service names.
Java→Python uses `http://ai:8000`; Java→PostgreSQL uses `db:5432`. Neither private
service is published by root Compose.

The opaque bearer is held only by the root browser-memory auth provider. It survives
Next.js client navigation and expires at the server after 86,400 seconds. Full-page
refresh, explicit logout, or a matching protected 401 requires sign-in again. No refresh
token, auth cookie, localStorage or sessionStorage is used. A delayed old-account
response cannot clear or populate a new account session. Navigating away during
login/current-user lookup cancels UI adoption; a failed account switch clears the
new credential and previous identity. Logout clears local state immediately and
requests Java revocation. Refresh/closing the browser does not revoke the server token;
it expires naturally. No personal learning data is embedded in server-rendered pages.

The client bounds requests to 20 seconds and responses to 1 MiB, sanitizes errors,
preserves safe support request IDs, displays rate-limit timing when exposed, omits
cookies and rejects redirects. `api:generate` produces both TypeScript declarations
and a bounded runtime response-validator artifact from the unchanged Java public
OpenAPI. All public success shapes/statuses are checked, including nested DTOs,
nullable fields, required fields, extra fields, arrays, UUIDs and timestamps. This
validates the published schema subset, not mathematical or pedagogical correctness.

The workspace serializes submissions. Message and answer retries retain the exact
submissionId, expectedVersion and payload after an uncertain response. No mutation is
automatically retried. Definitive validation/conflict errors offer canonical reload
and a fresh explicit submission while retaining input; known rejection can return to
saved history. Assignment/session creation and closure have no submission replay key,
so uncertain responses require reading saved records before another explicit action.
Submitted fields stay locked during unresolved requests. Refreshing the current
session preserves unsent question/answer drafts. Failed API calls never create demo
messages, scores or assignments.

## Learning workflows

1. Register/sign in; save optional educational level, goals, subjects and preferences.
   Java persists these real profile fields. Blank educational level explicitly maps
   to null; preferences never count as learning evidence.
2. Choose a topic and create a real Java session. Fractions permits supported authored
   teaching actions; unsupported topics keep the teaching composer disabled.
3. Submit a question. Display only committed messages and public source metadata;
   loading reflects the actual request, without fake streaming or fabricated thinking.
4. Explicitly assign an authored exercise. Answer in the separate exercise form.
   A numeric chat message is never graded. Hints use tracked teaching turns.
5. Display authoritative correct/incorrect/ambiguous feedback. Every submitted answer
   consumes its assignment, including ambiguous outcomes. Ambiguous attempts do not
   update decisive counts/scores. NextAction is visibly recommendation-only.
6. Read actual dashboard/progress/history. Show Not assessed until decisive evidence
   exists; present the returned decimal as a heuristic signal, never certified mastery.
   History and message feeds support keyset Load more pagination and deduplicate IDs.
7. Close sessions explicitly; they remain readable. Refresh saved records to see
   changes made elsewhere. There is no streaming, live push or background polling.

Markdown discards raw HTML, blocks unsafe link protocols, suppresses remote images,
and renders mathematics with KaTeX `trust:false`. The current Java authored teaching
catalog supports fractions; arithmetic/basic algebra support deterministic assessment.
No model call or educational release was enabled.

## Java and Docker startup

From repository root, copy `.env.example` to `.env` and supply fresh random
`DATABASE_PASSWORD` and `SERVICE_TOKEN` values (at least 32 characters for the latter).
Never put these values in frontend environment files or `NEXT_PUBLIC_*` variables.

```powershell
docker compose up --build -d db ai backend
docker compose --profile frontend up --build -d
```

The frontend profile builds the actual nonroot standalone Dockerfile. The browser
origin defaults to http://localhost:3000 and Java to http://localhost:8000.
`NEXT_PUBLIC_API_BASE_URL` is a public **build-time** setting; rebuild after changing
it. Root Compose remains development-only. PostgreSQL stays on its private network,
and Python stays on the application network. The frontend image build was attempted
but Docker Hub token retrieval timed out before the Node base image could resolve;
container runtime/nonroot verification remains open. Host production build is verified.

## Verification

```powershell
npm run api:generate
npm run lint
npm run format:check
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run test:browser
```

Playwright starts the production server when needed. Ordinary browser tests use an
explicitly intercepted failure fixture and prototype content, requiring no backend.
Set `$env:LIVE_JAVA='1'` with an isolated synthetic Java/Python/PostgreSQL stack ready
to include actual auth/profile/teaching/assessment/history/isolation, replay/conflict/outage and pagination journeys. Tests use authored mode only, with no model call. These create synthetic accounts;
use a disposable development database. Screenshots and accessibility results are
regenerated in `artifacts/`; traces are retained only for failures. Never share traces
of real authenticated accounts because network captures can contain credentials.

CI now defines a frontend job with clean npm install, contract drift, lint/types/unit/
build/Chromium checks and artifact capture. See root progress for exact-SHA remote
verification after the authorized publication. Live-Java browser cases are explicitly skipped in standalone CI;
the existing Java integration job remains separate. See root progress for actual counts.

Remaining checks include Firefox/WebKit, physical devices, screen-reader review,
measured performance budgets, and frontend container execution. Axe passing is a
limited automated check, not accessibility certification. ESLint 9 is retained for
Next's transitive plugin compatibility; npm reports that major as unsupported.
The lockfile overrides transitive KaTeX to the same current patched version used
directly; math rendering is regression-tested and the audit reports zero vulnerabilities.

## Verification and deployment handoff

Current actual results are in root `docs/progress.md`; frontend checks include
format/lint/strict TypeScript/unit/runtime-contract/production build and real Chromium
journeys with synthetic Java/Python/PostgreSQL records. Browser tests scan the seven
workspace views plus public/auth pages and capture desktop/mobile screenshots.
Cross-account session access is verified as 404, not exposed in the UI.

The frontend Dockerfile uses a separate multistage standalone build, UID10001 runtime,
static public assets and an HTTP healthcheck. Compose exposes frontend3000/Java8000
on localhost; Python/PostgreSQL stay private. Compose configuration validation passed.
The attempted image build could not resolve the Node base image because Docker Hub
OAuth token retrieval timed out; image execution, nonroot and container shutdown checks
remain unverified. Do not treat a host build as container verification.

Before an external release, resolve container connectivity and run the image; observe
exact-SHA CI after separately authorized publishing; test approved TLS/public origins
and 20s-vs-Java deadline settings in the target environment; arrange database backups,
secret rotation and operational monitoring under a separate deployment decision.
The current memory-only session and limited authored curriculum are explicit MVP
limitations. Broad LLM teaching and educational release need their existing qualified
review gates. No cloud infrastructure, publication, deployment or model call was made.
