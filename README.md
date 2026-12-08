# MentorOS AI

Day14 core backend lives in [backend/](backend/README.md), with Java-owned sessions,
authored assessments/history/progress and existing Python integration. Configure
DATABASE_PASSWORD and SERVICE_TOKEN in local untracked .env, then
`docker compose up --build -d db ai backend`. Both product phases are now owned by the
same lead sequentially. The Day15 [frontend design checkpoint](frontend/README.md)
now runs in `frontend/`. Approved Midnight/Paper now includes the real student
application at `/learn`: onboarding, dashboard, authored teaching, assessment,
progress and history. Container verification remains blocked; see frontend handoff.
See the [public contract](docs/API_CONTRACT.md) and [handoff](docs/backend-handoff.md).

The [student API contract](docs/API_CONTRACT.md) is separate from the internal AI
specification below. Run standalone host AI on port8001 if Java occupies8000.
See [progress](docs/progress.md) for actual verification and remaining release gates.

Standalone Python AI microservice with Day 12 operational safeguards and authored
fraction support, extending Day 10 adaptive learning orchestration on the
verified Day 8 extraction and Day 9 teaching graph. Java will own student records and PostgreSQL;
Python owns deterministic learning decisions and generated teaching language.

Python 3.12+ is required. PostgreSQL and Java are unnecessary. Ollama is needed only
for live `/generate` calls; deterministic decisions, assessment, mastery and misconception
analysis work without it.

## Run locally

PowerShell, from this repository:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements-tested.txt -e ".[dev]"
$env:SERVICE_TOKEN = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))")
$env:APP_ENV = "development"
$env:BACKEND_MODE = "mock"
.\.venv\Scripts\python.exe -m uvicorn mentoros_ai.main:app --host 127.0.0.1 --port 8000
```

On Linux/macOS use `python3.12 -m venv .venv`, `.venv/bin/python`, and `export` for
settings. `.env.example` lists configuration. Keep your token private; startup requires
at least 32 characters. The mock server starts with an **empty** fixture store. Send
an authorized inline context (the synthetic example below), or inject fixtures through
`create_app(loader=...)`. Unknown students are never created automatically.

From a second terminal with the same `SERVICE_TOKEN`:

```powershell
$headers = @{ Authorization = "Bearer $env:SERVICE_TOKEN" }
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/internal/v1/tutoring/decide -Method Post -Headers $headers -ContentType application/json -InFile docs/examples/tutoring-request.json
```

See [OpenAPI](docs/openapi.json), the [generated response example](docs/examples/tutoring-generation-response.json),
and the [prompt design](docs/architecture.md#teaching-generation).
`/openapi.json` and `/docs` require the service Bearer token too; interactive browser
Swagger loading requires an authenticated gateway that injects it. Import the exported
OpenAPI into your API client for local exploration.

## Generate a teaching response

Install and start Ollama separately, and ensure the configured model is available:

```powershell
ollama pull qwen2.5:3b
ollama serve
```

The Day 9 sample request includes explicitly synthetic learning context. With the
server running in another terminal and `SERVICE_TOKEN` set:

```powershell
$headers = @{ Authorization = "Bearer $env:SERVICE_TOKEN" }
Invoke-RestMethod http://127.0.0.1:8000/internal/v1/tutoring/generate -Method Post -Headers $headers -ContentType application/json -InFile docs/examples/tutoring-generation-request.json
```

The service selects an action deterministically, then the graph's generation node
builds a minimal prompt from the authorized context and calls the configured Ollama
model. Generated practice is explicitly ungraded. Active-exercise hints require a scoped
trusted question and approved, incremental author hints. The model may select a hint
verbatim; free-form solution text is rejected. Missing/unsafe hints receive a labeled
fallback. The model never receives a reference answer.

## Adaptive learning across turns

`POST /internal/v1/tutoring/adapt` accepts the existing tutoring fields, with optional
`answer_learning` (aware attempt time and hint count) and `generate_teaching` (default
true). For an answer, provide a trusted `assessment_input` and an authorized context
whose `active_exercise` contains the question, assignment/topic IDs and difficulty.
The current mastery and previous decisive timestamp come from that context snapshot.

The response combines the existing decision/assessment envelope with a mastery proposal,
misconception analysis and a deterministic `next_action`. None of these are saved.
Java must check the snapshot version and atomically commit its owned records. The next
turn must supply that updated context again; Python remembers no session between calls.

Run the five-turn synthetic scenario without Ollama:

```powershell
.\.venv\Scripts\python.exe scripts/demo_adaptive.py
```

It explains fractions, evaluates two distinct authored wrong answers, explicitly
simulates consuming their proposals, then teaches a worked example from the updated
snapshot. A correct answer increases the proposed score without erasing the confirmed
response-pattern evidence. Every synthetic revision and uncommitted result is printed.
For optional live teaching use `scripts/demo_adaptive.py --live` with Ollama running;
the script reports the actual generation/fallback status without substituting models.

See [answer request](docs/examples/adaptive-answer-request.json),
[answer result](docs/examples/adaptive-answer-response.json),
[trusted hint example](docs/examples/adaptive-hint-request.json), and the
[Day 10 report](docs/day10-report.md).

## Demonstrate and verify

```powershell
.\.venv\Scripts\python.exe scripts/demo_ai.py
.\.venv\Scripts\python.exe scripts/demo_adaptive.py
.\.venv\Scripts\python.exe scripts/smoke_server.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src tests scripts
.\.venv\Scripts\python.exe -m mypy src/mentoros_ai
.\.venv\Scripts\python.exe -m pip check
```

The demo evaluates two real authored fraction errors using isolated SymPy processes.
One distinct exercise gives confidence `0.400` and the tutor still selects `explain`.
Two give `0.600` and select `worked_example`. The demo explicitly consumes proposals
into an injected, synthetic, non-durable adapter. Restarting loses that demo memory.
HTTP calculation endpoints do not mutate it. Core tests inject fake chat models and never contact Ollama. `/decide` is deterministic;
`/generate` invokes Ollama only after the graph selects its action. If Ollama is down,
the API returns clearly labeled safe fallback content rather than invented model output.

## Internal capabilities

| Endpoint | Result |
|---|---|
| `GET /health` | Process health; public, no dependency readiness claim |
| `POST /internal/v1/tutoring/decide` | Context -> diagnosis -> teaching action; explicit answer path supported |
| `POST /internal/v1/assessment/evaluate` | Restricted, isolated mathematical evaluation; private pattern suggestions |
| `POST /internal/v1/mastery/calculate` | Unchanged `heuristic-v1` proposed score and audit details |
| `POST /internal/v1/misconceptions/analyze` | Distinct-exercise evidence -> heuristic confidence -> confirmation proposal |
| `POST /internal/v1/tutoring/generate` | Deterministic action followed by bounded, typed Ollama teaching content |
| `POST /internal/v1/tutoring/adapt` | Unified teaching or assessment, learning proposals and next-step recommendation |

Internal APIs accept authenticated backend services only. All successful AI operations
say `persistence: "not_committed"`. Java must authorize student/session/assignment
ownership, validate authoritative evidence and commit the records.

## Layout

```text
src/mentoros_ai/
  agent/          typed state, original graph/nodes/routing, application service
  teaching/       deterministic strategy and mastery classification
  assessment/     restricted parser, spawned worker, evaluator, authored patterns
  mastery/        exact Day 7 policy and pure proposal service
  misconceptions/ Day 8 confidence policy and validated evidence analysis
  contracts/      versioned context, tutoring, assessment, learning and error schemas
  adapters/       injected in-memory and typed Java HTTP context loaders
  llm/            Ollama factory and bounded invocation helpers
  core/           configuration, sanitized errors and structured logging
  main.py         authenticated FastAPI application
```

Read [architecture](docs/architecture.md), [API contracts](docs/api-contracts.md),
[data ownership](docs/data-ownership.md), and the [Java handoff](docs/backend-handoff.md).
The [preservation audit](docs/integrated-day8-reference.md) explains every historical
test and the original source mappings. [Progress](docs/progress.md) records actual
verification; [roadmap](docs/roadmap.md) defines the revised Days 9-12.

## Container

```powershell
docker build -t mentoros-ai .
docker run --rm -p 127.0.0.1:8000:8000 -e SERVICE_TOKEN -e APP_ENV=development -e BACKEND_MODE=mock -e TEACHING_MODE=authored mentoros-ai
```

Production rejects mock mode. Configure `APP_ENV=production`, `BACKEND_MODE=http`,
separate strong `SERVICE_TOKEN` and `BACKEND_TOKEN`, and an HTTPS Java endpoint.
Deploy behind private networking and TLS, with gateway rate/concurrency limits.
The Java context endpoint is currently a published contract tested with mock HTTP.

## Operational modes and reproducible verification

`TEACHING_MODE=authored` serves a small deterministic fractions catalog, including
arithmetic prerequisite review, exact approved exercise hints, ungraded practice
and diagnostic questions. It uses `generation_status=fallback`,
`fallback_code=authored_safe_content`, `model=authored-fractions-v1`, and
`prompt_version=day12-authored-v1`; it is never labeled LLM-generated. Unsupported
topics return unavailable. Active assignments do not receive solved numeric examples.
`TEACHING_MODE=disabled` returns unavailable `generation_disabled` for teaching while
deterministic decisions and assessment continue. Neither mode invokes a model.

When unset, production defaults to authored; development/test retain llm compatibility.
Production explicitly rejects llm mode, reused inbound/outbound tokens, weak/blank
credentials, mock backend and non-HTTPS backend URLs. Development llm mode remains
experimental: the default model is still `qwen2.5:3b`, and the separate `qwen3.5:9b`
single-call observation is not a replacement quality baseline. Do not run live model
checks without an approved budget. External content tracing is blocked; the three
`LANGSMITH_TRACING`, `LANGCHAIN_TRACING_V2`, `LANGCHAIN_TRACING` flags must be false.

Run these from the repository root using the existing Python 3.12 environment:

```powershell
$env:PYTHONPATH = "src;."
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src tests scripts evaluation
.\.venv\Scripts\python.exe -m mypy src/mentoros_ai scripts evaluation
.\.venv\Scripts\python.exe -m evaluation validate
.\.venv\Scripts\python.exe -m evaluation fixtures --output .venv/day11-controls.json
.\.venv\Scripts\python.exe -m evaluation.day12
.\.venv\Scripts\python.exe scripts/verify_wheel.py
.\.venv\Scripts\python.exe scripts/smoke_image.py --image mentoros-ai:local
```

The wheel script creates isolated build/runtime environments, installs constrained
dependencies and verifies installed imports plus real HTTP/SymPy smoke. The image
script requires Docker/base-image access, runs nonroot over loopback, probes auth,
authored content, assessment and stalled-request shutdown, then removes only its own
containers. These scripts may download build dependencies/base images; they never
download/call models or publish an image. CI runs these same checks without Java,
PostgreSQL or Ollama. See [Java handoff/runbook](docs/backend-handoff.md) for internal
deployment, readiness, timeout and rollback responsibilities.

Authored equations have deterministic regression evidence; prose and pedagogy still
need qualified human review. Day 11 frozen evidence and submitted AI scores remain
separate and unchanged. Operational/backend-integration readiness is not permission
for learner-facing educational release or proof of learning gains.

## Limits and next learning step

No accounts, session CRUD, durable messages, score writes or history APIs live here.
Only two authored misconception patterns are supported. Confidence is a heuristic,
not a probability or psychological diagnosis. Correct answers do not resolve or decay
misconceptions. Math grammar intentionally excludes functions, general equations and
symbolic denominators. Windows uses grammar/process deadlines; Unix additionally
applies worker CPU/address-space limits. No AI checkpointer is configured.

Before Day 11, study the injected ContextLoader, stateless LangGraph execution,
adaptive planner, hint boundary, generated-language evaluation and snapshot/version checks.
The LLM generates text only after the deterministic policy selects an action; answer
keys and correctness decisions remain outside the LLM.
