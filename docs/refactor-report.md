> Historical Day 8 refactor report, retained for its original completion record. Day 9
> has since implemented authenticated `/internal/v1/tutoring/generate`; see
> [Day 9 report](day9-report.md), [current progress](progress.md), and
> [current roadmap](roadmap.md).
>
> This historical report describes the pre-Day-9 state. Its old endpoint and roadmap
> statements below have been superseded by the Day 9 implementation.

> Historical Day 8 refactor report, retained for its original completion record. Day 9
> has since implemented authenticated `/internal/v1/tutoring/generate`; see
> [Day 9 report](day9-report.md) and [current progress](progress.md).

> This historical report describes the pre-Day-9 state. The old endpoint and roadmap
> statements below have been superseded by the Day 9 implementation.

# Standalone AI refactor report

1. **Git:** branch `refactor/standalone-ai-service`. The change/report are committed
   together; obtain the exact refactor commit with `git log -1 --format=%H`. The final
   owner-facing report supplies that SHA. No push or remote CI success is claimed.
2. **Result:** independently installable Python AI service after completed Day 8;
   no PostgreSQL, Java or Ollama required for deterministic operations. No Day 9 work.
3. **Preservation:** exact integrated commit `8d08703c3a6122cd916ec06bdeffa16ac7794e44`
   is tagged `archive/day8-integrated-8d08703`. Original models, seven migrations,
   transaction/privacy/restart tests and historical docs remain recoverable.
4. **Moved/refactored files:** graph to `agent`, strategy to `teaching`, math to
   `assessment`, policies to `mastery`/`misconceptions`, provider to `llm`, educational
   schemas to `contracts`. [Full mapping](integrated-day8-reference.md).
5. **Backend ownership removed:** students/sessions/messages/curriculum/assignments,
   attempts, scores/audits, ledger/summaries/events, public progress/history, ORM,
   migrations and authoritative transactions. They are future Java responsibilities.
6. **Folder structure:** [README layout](../README.md#layout); new runtime root is
   `src/mentoros_ai`. Source package has no old ORM imports.
7. **Endpoints:** `/health`, `/internal/v1/tutoring/decide`, `/assessment/evaluate`,
   `/mastery/calculate`, `/misconceptions/analyze` under the same internal v1 prefix;
   `/tutoring/generate` returns 501. [OpenAPI](openapi.json).
8. **Adapters:** per-instance injected synthetic fixtures and explicit non-durable
   accumulation; future Java HTTP context loader with injected token, total/per-call
   deadline, schema/identity/exercise/version checks, capped response and no fallback.
9. **Assessment/mastery:** original restricted spawned SymPy engine and exact
   heuristic-v1 Decimal arithmetic. Keys stay outside graph state/logs/responses.
   Results and typed event/audit metadata are proposals, never fabricated DB writes.
10. **Day 8:** authored-match-v1, two original patterns/four exercises, scoped ledger
    provenance and exercise deduplication. Support 1/2/3/4+ gives .400/.600/.800/.900.
    Only confirmed repeated evidence adapts default teaching. Explicit requests keep
    priority. No automatic resolution or decay.
11. **Verification:** baseline 307 passed; standalone 293 passed, no skips/failures.
    Fresh install/wheel, Ruff, mypy (46 files), pip check, demo, real HTTP API and
    real SymPy passed. [Exact commands/results](progress.md). 210 original AI cases
    remain active; the other 97 original integrated cases remain in the recovery tag.
12. **Limits:** Docker Hub connectivity prevented image verification; remote CI not
    run for unpublished refactor; Java unbuilt; mocks non-durable; limited grammar and
    authored catalog; confidence uncalibrated; no distributed transaction or live
    teaching generation. [Details](progress.md#limits-and-readiness).
13. **Run:** follow [local setup](../README.md#run-locally), set a fresh SERVICE_TOKEN,
    run `uvicorn mentoros_ai.main:app --host 127.0.0.1 --port 8000`, or run
    `python scripts/demo_ai.py` for the synthetic multi-turn demonstration.
14. **Java handoff:** [backend-handoff.md](backend-handoff.md) specifies entities,
    ownership, sample JSON/OpenAPI, bounded calls, optimistic version checks, replay,
    uniqueness, atomic commits, lifecycle/deletion, pagination and consumer tests.
15. **Day 9 readiness:** ready for context-grounded Ollama generation without Java.
    Study ContextLoader, fresh graph state, trusted evidence and snapshot/commit
    separation. Keep generated language separate from mathematical correctness.

A plain-language example: Java will load the student's records and ask Python what
teaching action fits. Python can evaluate an answer and propose how the score and
pattern evidence should change. Java must then safely save those proposals. Today an
explicit synthetic adapter takes Java's place for demonstrations; that memory disappears
on restart and must never be treated as a student's permanent learning record.
