# MentorOS Java backend: Day 14

Current checkpoint implements owned teaching sessions/history, authored assignments,
existing Python AI integration, verified assessment/progress and dashboard. Next.js/
TypeScript frontend development is deferred until this checkpoint is reviewed under
the separate advanced UI prompt. The same lead now owns both sequential phases.

Complete frontend-facing schemas, workflows, failure/loading/replay behavior and
limits: [API_CONTRACT.md](../docs/API_CONTRACT.md). System/data ownership architecture:
[architecture](../docs/architecture.md), [backend integration handoff](../docs/backend-handoff.md).
Actual verification and remaining gates: [progress](../docs/progress.md).

For root Compose, set **both** DATABASE_PASSWORD and SERVICE_TOKEN (fresh random
development secrets) in untracked .env. `docker compose up --build -d db ai backend`
starts Java 8000, private PostgreSQL and private authored-mode Python. Java uses
AI_BASE_URL=http://ai:8000; PostgreSQL remains at db:5432 with no host port. Python
gets no database URL/password, and frontend is an optional future profile.

Native Java additionally needs AI_BASE_URL=http://localhost:8001 and AI_SERVICE_TOKEN
matching the separately launched Python SERVICE_TOKEN. Start Python on 8001 with
TEACHING_MODE=authored and keep tracing disabled. No Ollama/model download/inference
is required for this verified path. AI transport uses no redirects/retries, 12s total
deadline by default (1..30 seconds) and four concurrent calls per Java process. Missing service
token returns controlled 503 for learning, without breaking account/profile startup.

Verifier now builds both service images, waits for Python readiness, runs real
Java/Python/PostgreSQL teaching/assessment journeys, committed replay, conflict races,
forced post-AI database rollback, restart persistence and AI/database outage checks.
No generated fake success is used in this integration path; separate local HTTP fault
tests verify malformed/timeout/scope responses.

Java 21/Spring Boot 3.5, Spring JDBC, PostgreSQL 16 and Flyway. This modular application
owns identity and durable student records. Existing `../src/mentoros_ai` stays separate;
no graph, AI policy, default model or frozen evaluation is changed.

See [student API contract](../docs/API_CONTRACT.md), generated
[public OpenAPI](../docs/backend-openapi.json) and [current evidence](../docs/progress.md).
The existing `../docs/openapi.json` remains the internal AI contract.

## Docker development

From the repository root, copy `.env.example` to an untracked `.env` and set
`DATABASE_PASSWORD` and `SERVICE_TOKEN` to fresh random development secrets. Do not reuse production
credentials. Start with Docker Desktop running Linux containers:

```powershell
docker compose up --build -d db ai backend
docker compose ps
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/ready
docker compose logs backend
docker compose down
```

The backend binds only 127.0.0.1:8000. PostgreSQL has no published port and retains data
in the named `postgres_data` volume; `down` preserves it. Never use `down -v` against
data you need. Flyway applies versioned migrations at startup under its schema lock,
validates prior checksums and refuses destructive clean. Apply migrations through
one controlled application rollout; this MVP does not use separate migration/admin
database credentials yet. Database backups/restore and least-privilege production
roles require operational design before deployment. Roll application images back
only when compatible with the current schema; there is no destructive down migration.

The `ai` service builds the existing Python service with authored
teaching and no model calls. Java connects over private Docker networking; keep SERVICE_TOKEN
private and at least 32 characters. Existing root Python commands still run independently,
but move a host AI server to port 8001 if Java uses 8000. `OLLAMA_BASE_URL` remains
configurable as `http://host.docker.internal:11434`; no model weights enter images.

The optional `frontend` profile requires a future `FRONTEND_IMAGE`,
serving port 3000. No frontend image, source or browser integration is provided/verified
by Day 14. Browser code must use host URL `http://localhost:8000`, not Docker's `backend`
hostname; its image and URL configuration are deferred to the frontend phase.

## Native development

Install JDK 21 and Maven 3.9, and provide a **separate development PostgreSQL database**.
Flyway will create tables there; do not point tests at an existing product database.
Spring does not automatically load backend/.env; export values before Maven:

```powershell
Set-Location backend
$env:DATABASE_URL = 'jdbc:postgresql://localhost:5432/mentoros_dev'
$env:DATABASE_USERNAME = 'mentoros'
# Set DATABASE_PASSWORD through your local secret/environment manager.
$env:FRONTEND_ORIGINS = 'http://localhost:3000'
mvn -B --no-transfer-progress spring-boot:run
```

Native tests need a dedicated empty PostgreSQL database in DATABASE_URL and the same
credential variables, then `mvn -B --no-transfer-progress verify`. Integration tests
persist only synthetic rows; do not use a production/shared development database.

## Reproducible verification without host Java

From the repository root, with Docker and Python 3.12:

```powershell
.\.venv\Scripts\python.exe backend/scripts/verify.py
.\.venv\Scripts\python.exe backend/scripts/validate_public_contract.py
```

The first bounded script creates a randomly named PostgreSQL container/private Docker
network, runs Maven's real HTTP/JDBC tests, builds the nonroot image, verifies session/
profile/learning persistence across restart, repeated Flyway validation, transactional
rollback/concurrency, AI/database outages, generated OpenAPI drift and actual root Compose startup,
then removes only owned test
resources. Dependencies/base images may download; no model/provider call or cloud
resource is used. Docker build/Maven steps each have a 600s deadline; readiness 90s.
Maven dependencies are cached under ignored `.venv/day13-m2`. Image `mentoros-backend:day13-local`
is retained locally. `--skip-image` runs only Maven tests; it does not verify Docker.
For an intentional contract change, run with `--export`, review the generated diff,
validate the schema and coordinate with the frontend owner before publication.

## Security and limits

Bearer tokens expire after 24h and logout revokes the current token. Store tokens only
in browser memory; no refresh cookie, password reset, email verification, account
deletion or remote session management exists yet. BCrypt cost 12 uses a 12..72 UTF-8
byte password policy; passwords are never trimmed. Database tokens are SHA256 digests
of 256 random bits. Registration/profile/session creation is transactional; profile
patches lock their row. Identity is derived only from the authenticated token.

Use explicit allowed origins, TLS ingress, gateway total request/concurrency/rate limits,
strong database credentials and restricted networking before deployment. The local
per-process 30/minute authentication limit counts the direct peer IP, ignores forwarded
headers and is not a distributed attack defense. JSON bodies are limited to 16 KiB.
Logs and error responses omit request bodies/passwords/tokens/internal exceptions;
do not enable debug request/SQL logging with real student data. Expired sessions are
rejected but are not yet scheduled for deletion. Privacy retention/deletion, backups,
credential rotation and broader security review remain release work.

No public deployment or educational release is approved. The AI's authored/disabled
production guard and outstanding human pedagogical review requirements remain intact.
