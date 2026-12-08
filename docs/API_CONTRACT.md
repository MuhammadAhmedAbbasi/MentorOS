# Student backend contract: Days 13-14

Local coordination contract prepared 2026-12-07. The user selected **Java/Spring Boot** for
`backend/`, retaining the existing Python AI service. Backend and frontend are now
sequential phases owned by the same lead; frontend begins after checkpoint review.
This document is the shared handoff, not proof of browser acceptance.

Day16 frontend now consumes this unchanged public contract from `/learn`, after
memory-only Java authentication. Generated TypeScript/runtime response schemas,
canonical conflict recovery, explicit assessment assignments and exact turn replay
are implemented in frontend/. Actual browser evidence is in progress; public schema
and Java/Python contracts are preserved. See frontend/README.md for routes/workflows.

The existing [openapi.json](openapi.json) and [internal contract](api-contracts.md)
remain the executable **internal AI** API. The Java backend's public specification
is generated from its running application at `/v3/api-docs` into
[backend-openapi.json](backend-openapi.json). Do not generate public
teaching endpoints that do not exist. OpenAPI generation is disabled by default;
enable `OPENAPI_ENABLED=true` only for development/export.

## Authentication and browser behavior

Local backend URL: `http://localhost:8000`. Local frontend origin:
`http://localhost:3000`; configure an explicit comma-separated `FRONTEND_ORIGINS`
allowlist. No wildcard origins or credentialed cookies. Send JSON with
`Content-Type: application/json`; protected calls also send
`Authorization: Bearer <accessToken>`. Keep the token in browser memory; never put
it in URLs or logs. A full page reload requires login again unless a separately
reviewed browser session design is introduced. No refresh token exists.

Registration and login return an opaque token valid for 86,400 seconds. Each login
creates an independent session; logout revokes only the presented token. An expired
or revoked token yields 401. The database stores token digests, not raw tokens.
The backend accepts no client student ID as authentication. It sets no auth cookies;
CSRF middleware is disabled because authentication requires an explicit bearer header.
HTTPS is required at the gateway for deployment; Compose is local development only.

API field names are camelCase; IDs are UUID strings and timestamps are UTC RFC3339
strings. Unknown JSON fields are rejected. Requests are bounded to 16 KiB. Do not
automatically retry registration/login: they create state. Disable duplicate submit
buttons, display a loading state, and offer an explicit retry after network errors.
Day 13 has no AI request or inference loading flow.

## Implemented endpoints

These routes are implemented for Day 13; actual verification is recorded in
[progress](progress.md). Auth/profile lists and pagination are unnecessary because
these endpoints operate on the current student only.

| Method and path | Auth | Request | Success | Other statuses |
|---|---|---|---|---|
| GET `/health` | Public | None | 200 `{ "status":"ok", "service":"mentoros-backend" }` | Process unavailable |
| GET `/ready` | Public | None | 200 `{ "status":"ready" }` after DB probe | 503 database_unavailable |
| POST `/api/v1/auth/register` | Public | Credentials | 201 AuthResult | 409 email_already_registered; 422; 429 |
| POST `/api/v1/auth/login` | Public | Credentials | 200 AuthResult | 401 invalid_credentials; 422; 429 |
| POST `/api/v1/auth/logout` | Bearer | No body | 204, no response body | 401 |
| GET `/api/v1/auth/me` | Bearer | None | 200 User | 401 |
| GET `/api/v1/students/me` | Bearer | None | 200 Profile | 401; 404 profile_not_found |
| PATCH `/api/v1/students/me` | Bearer | Partial profile | 200 full Profile | 401; 404; 422 |

All JSON routes may return sanitized 500 internal_error. Oversized requests return
413 request_too_large; unsupported methods/media return 405 method_not_allowed or
415 unsupported_media_type. Authentication/authorization return 401 unauthorized or
403 forbidden. Authentication attempts are limited to 30/minute per direct peer
address per process by default (429 rate_limited, `Retry-After: 60`). A gateway must
provide deployment-wide limits; forwarded IP headers are not trusted.

## Schemas and examples

Credentials require `email` (email string, maximum 254 characters) and `password`
(12 through 72 UTF-8 bytes, maximum 72 characters). Passwords are not trimmed;
non-ASCII bytes count toward the BCrypt limit. Email is normalized to lowercase.
Invalid credentials never disclose whether the account exists. Invalid request
shape or password registration policy returns 422.

```json
{"email":"learner@example.test","password":"example-only-passphrase"}
```

User has required `id` (UUID), `email` (string), and `createdAt` (timestamp).
AuthResult has required `accessToken` (opaque string), `tokenType` (`Bearer`),
`expiresIn` (integer seconds), and `user` (User). Token below is a placeholder.

```json
{
  "accessToken":"<opaque-session-token>","tokenType":"Bearer","expiresIn":86400,
  "user":{"id":"58fc523b-f707-4637-a8d6-210a8308040e","email":"learner@example.test","createdAt":"2026-12-07T07:00:00Z"}
}
```

Profile always includes `userId` (UUID), `email`, `educationalLevel` (nullable string,
maximum 80), `learningGoals` (string, maximum 1000), `subjectsOfInterest` (array,
maximum 20 nonblank strings of maximum 80 each), `learningPreferences` (string,
maximum 1000), `onboardingComplete` (boolean), and `updatedAt` (timestamp).
New profiles have null educational level, empty strings/subjects and false onboarding.
These are preferences and onboarding status, never evidence of mastery.

```json
{
  "userId":"58fc523b-f707-4637-a8d6-210a8308040e","email":"learner@example.test",
  "educationalLevel":null,"learningGoals":"","subjectsOfInterest":[],
  "learningPreferences":"","onboardingComplete":false,"updatedAt":"2026-12-07T07:00:00Z"
}
```

PATCH accepts only `educationalLevel`, `learningGoals`, `subjectsOfInterest`,
`learningPreferences`, `onboardingComplete`. Every field is optional; omitted values
are preserved. Explicit null clears educationalLevel; null is invalid for other fields.
Empty subject arrays and empty preference/goal strings are valid. Identity/email and
timestamps cannot be patched. Updates lock the profile row to preserve omitted fields
under concurrent changes.

```json
{"educationalLevel":"Grade 7","learningGoals":"Understand fractions","subjectsOfInterest":["math"],"onboardingComplete":true}
```

Errors use the same envelope across API/security validation, with a generated UUID
also returned in `X-Request-ID`. Error bodies omit rejected values and internal details.

```json
{"error":{"code":"invalid_request","requestId":"5067a93e-e59a-436b-bf7d-c031468dfd55"}}
```

## Day 14 learning contract

The same lead develops backend and frontend in sequential phases. Frontend work waits
for review of this backend checkpoint and a separate advanced UI prompt. These are
backend routes; the browser never receives AI service tokens or calls Python directly.
Actual generated [backend-openapi.json](backend-openapi.json) defines executable schemas;
verification status is in [progress](progress.md). No streaming endpoint is implemented.

| Method/path | Request | Success |
|---|---|---|
| GET `/api/v1/subjects` | None | 200 array of `{id,code,name}` |
| GET `/api/v1/subjects/{subjectId}/topics` | UUID | 200 array of `{id,subjectId,code,name,teachingSupported}` |
| GET `/api/v1/assessments` | Optional `topicId` UUID | 200 finite authored exercise array |
| GET `/api/v1/assessments/{exerciseId}` | UUID | 200 authored exercise |
| POST `/api/v1/teaching/sessions` | `{topicId,title?}`; title<=120 | 201 Session |
| GET `/api/v1/teaching/sessions` | `after=0`, `limit=20` (1..50) | 200 Page<Session> |
| GET `/api/v1/teaching/sessions/{sessionId}` | UUID | 200 owned Session |
| POST `/api/v1/teaching/sessions/{sessionId}/assignments` | `{exerciseId,expectedVersion}` | 201 updated Session |
| POST `/api/v1/teaching/sessions/{sessionId}/messages` | SendMessage | 200 committed TurnResult |
| GET `/api/v1/teaching/sessions/{sessionId}/messages` | `after=0`, `limit=20` (1..50) | 200 Page<Message> |
| POST `/api/v1/teaching/sessions/{sessionId}/close` | `{expectedVersion}` | 200 updated Session |
| POST `/api/v1/assessments/{exerciseId}/attempts` | Answer | 200 committed TurnResult |
| GET `/api/v1/progress/me` | None | 200 Progress |
| GET `/api/v1/dashboard/me` | None | 200 Dashboard |

All routes require the existing student bearer token. Missing/foreign sessions return
404 without revealing another student's identity. Unknown catalog IDs return 404;
malformed UUID/query/JSON/bounds return 422. Closed/stale versions, changed/active
assignments or conflicting submission reuse return 409 with a specific safe error code.
AI failures return502 `ai_invalid_response`,503 `ai_unavailable`/`ai_not_configured`/
`ai_busy`, or504 `ai_timeout`. AI calls have no automatic retry. Failed turns commit
no messages, progress or submission result. Database failures remain sanitized500/503.

Session has required `id` UUID, `cursor` integer, `topicId`, `topicCode`, `title`,
`status` (`active`/`closed`), `version` nonnegative integer, `createdAt`, `updatedAt`,
and nullable `activeAssignment`. Assignment has `id`, `exerciseId`, `question`,
`difficulty`1..10, `hintsAvailable` boolean and `hintsUsed` integer. Only one assignment
can be active; answering consumes it even when ambiguous. Explicitly request a new
assignment before another answer. Assigning/closing advances session version.

Authored assessment has `id`, `topicId`, `topicCode`, `question`, `difficulty`,
`hintsAvailable`. Correct answers, detector expressions and hint text stay private.
Hints are requested through a message with requestedAction `hint`, so Java records
delivered assistance. Asking questions or viewing content never counts as mastery.

Page is `{items:[...],nextCursor:integer|null}`. Feed order is ascending immutable
database sequence. Start at `after=0`; when nextCursor is nonnull, pass it as `after`.
Null means no further page observed. Sessions expose their cursor; messages expose
`sequence`. Query only one student's/session's feed. Catalogs are finite (three topics,
six exercises); they are not unbounded history feeds and have no pagination.

SendMessage requires `submissionId` UUID, `expectedVersion` integer and `message`
(nonblank 1..4000 characters). Optional `requestedAction` enum:
`explain`, `hint`, `worked_example`, `review_prerequisite`, `practice`, `diagnose`.
Messages always use conversation intent; numeric text is never inferred as an answer.

```json
{"submissionId":"31c92dda-b225-4da3-8975-e4cda35f5beb","expectedVersion":0,"message":"Help me understand fractions.","requestedAction":"explain"}
```

Answer requires `sessionId`, `assignmentId`, `submissionId` UUIDs, `expectedVersion`
and nonblank `answer`1..256 characters. The exercise URL and assignment must match the
owned session/topic. No client score/reference/rules/hint count/context is accepted.

```json
{"sessionId":"54182f98-61ac-4e0a-9498-4e917d59bfdf","assignmentId":"c921ce03-36fd-4d24-85ca-6f5dc7b4b41e","submissionId":"16ca016f-0712-4588-a91a-01a57b1b4aa5","expectedVersion":2,"answer":"2/5"}
```

Keep the same submission UUID **and exact payload/version** for a retry after a lost
response. A committed duplicate returns its original TurnResult without further AI
calls/scoring. Reusing that UUID with different content/path returns409. On
`stale_version`/`stale_learning_context`, reload session/progress and ask the student
to retry with a fresh submission UUID/current version. Do not blindly loop conflicts.
Serialize turns within the workspace; other sessions may update learning context.

TurnResult: `{submissionId,sessionId,version,messages,assessment,progress,nextAction,
persistence:"committed"}`. Messages contains the committed student/assistant pair.
Message has `id`, `sequence`, `role` (`student`/`assistant`), `content`, nullable
`teaching`, `createdAt`. Teaching metadata is `{kind,generationStatus,model,
promptVersion,fallbackCode}`; no hidden prompts, internal evidence or raw AI JSON.

Conversation turns have null assessment/progress. Assessment turns have null teaching
metadata and `{attemptId,assignmentId,submissionId,result,reason,evaluatorVersion}`;
`result` is correct/incorrect/ambiguous. `progress` has string Decimal `score`, integer
`assessedAttempts` (decisive correct+incorrect only), `policyVersion:"heuristic-v1"`.
Ambiguous inputs are stored as attempts but do not alter decisive count/score/recency.
NextAction has `{action,reason,basis,assignmentStatus:"recommendation_only"}`. It is
a recommendation; the frontend must explicitly create an authored assignment when
appropriate. Generated or authored practice text never becomes graded automatically.

Progress: `{topics:[{topicId,topicCode,topicName,score,assessedAttempts,lastAttemptAt,
policyVersion}],totalAttempts,correctAttempts,incorrectAttempts,ambiguousAttempts}`.
Score is a bounded heuristic, not calibrated confidence or certified mastery. An
unassessed topic may have a 0.000 score/count 0/null timestamp because a session exists;
render it as **not assessed**, not failure. Empty new-account progress is `topics:[]`
and zero counts. Dashboard combines `profile`, `subjects`, latest five `recentSessions`,
`progress`, and `recommendation:null`. It invents no dashboard recommendation policy.

## Supported capabilities and loading states

Authored teaching is limited to fractions; arithmetic/basic algebra support authored
deterministic assessment but teaching is explicitly unavailable. Display source labels:
`fallback/authored_safe_content`, model `authored-fractions-v1`, prompt
`day12-authored-v1` means authored educational content, not an LLM outage. Unsupported
content uses `unavailable`; show a supported-topic or review option. Preserve exact
approved hints. Learner-facing educational release still needs qualified review.

Java's default total AI deadline is 12s (configurable 1..30), four in-flight calls per
process. Use a frontend request deadline comfortably above this plus database/network
overhead (for example20s for the local authored flow), show a visible loading indicator,
prevent duplicate send, retain unsent input on errors, and reconcile timeout retries
using the same submission UUID. Nothing streams or partially commits. Development
LLM mode is not enabled by Compose or verified here; no model/default/provider changes.

Java supplies at most six bounded recent messages, current topic/mastery, verified
prerequisite evidence, at most100 private scoped observation records and an active
authored exercise with solution-free hints. Keys travel only in the transient answer
request to the restricted evaluator. Java verifies response scope/version/source and
proposal structure, then checks session/current-topic/student-learning revisions and
atomically commits. Python's `not_committed` remains internal; Java reports committed
only after its database transaction succeeds. No `/internal/v1/learning-context`
endpoint is needed in this inline-snapshot mode.
