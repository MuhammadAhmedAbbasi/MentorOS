# Revised roadmap after the Day 8 extraction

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
| Day 11: AI reliability and educational evaluation | Golden cases, math accuracy, teaching relevance, hallucination/injection resistance, malformed-input recovery, privacy/leakage checks and latency/concurrency measurements. |
| Day 12: AI microservice completion | Stable contracts, production configuration, image/readiness/logging/tracing design, deployment guide, mock demo, Java integration and limitations. Ready for backend integration, not the entire product's production launch. |
| After Day 12 | Java backend against contracts, then frontend, then cross-service/educational acceptance tests. |

Before Day 11, study generated-language evaluation, untrusted prompt inputs, transient
graph state versus durable student records, evidence confidence, optimistic version
checks and deterministic policy/generation separation. Use `scripts/demo_ai.py` to see
both a fake-model teaching response and the two-exercise misconception adaptation.

Future backlog: real end-user authentication in Java, policy-calibrated mastery and
misconception resolution, wider authored catalogs, subjects, retrieval, streaming,
teacher/parent experiences and production abuse controls. Do not add these during extraction.
