# Current scope

Day 14 latest authorization supersedes the Day 13-only paragraph below: finish core
Java backend/AI integration, authenticated sessions/history, Java-owned bounded context,
verified assessments/progress/dashboard and Docker/contract/testing/handoff. Sequential
frontend Next.js/TypeScript work waits for Days 15-16 backend checkpoint review. Python
AI engine/internal API/frozen evidence/policies remain unchanged. No live model call,
publishing or deployment is implied. See current roadmap acceptance criteria.

Day 13 (authorized 2026-12-07) additionally establishes a separate **Java** backend/.
The user explicitly retained Java after reviewing the Python-centric master prompt.
Implement only PostgreSQL/Flyway foundation, end-user registration/login/logout/me,
own-profile retrieval/update, Docker setup and frontend API contracts. Preserve the
standalone AI behavior below. Day 14 learning APIs/frontend/live inference/deployment
are outside this authorization. See the current [roadmap](roadmap.md) acceptance
checklist and [public student contract](API_CONTRACT.md).

This repository builds the standalone Python MentorOS AI service after completed Day 8.
It preserves tutoring decisions, safe mathematical assessment, heuristic-v1 mastery,
authored-match-v1 misconception evidence and Ollama invocation infrastructure.

The service must install/start without PostgreSQL or Java, support validated synthetic
context and a typed future Java HTTP adapter, authenticate internal callers, bound
inputs/external work, protect reference answers and return uncommitted proposals.

Authoritative student/session/curriculum/assignment/message/attempt/mastery/memory/event
storage, migrations, transactions, identity, lifecycle and public history APIs belong
to future Java. Day 9 generation uses the existing Ollama abstraction. Day 10 composes
that graph with safe assessment, learning proposals, deterministic next-action planning
and explicitly versioned synthetic continuity. No frontend or Java implementation is
part of this milestone.

See [architecture](architecture.md), [contracts](api-contracts.md), [data ownership](data-ownership.md),
[backend handoff](backend-handoff.md) and [roadmap](roadmap.md). Original integrated
requirements and all Day 1-8 documentation remain in the [recovery reference](integrated-day8-reference.md).
