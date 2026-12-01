# Revised roadmap after the Day 8 extraction

Days 1-8 are preserved at `archive/day8-integrated-8d08703`. Their completed AI
intelligence now lives in a standalone Python package; persistence belongs to future
Java development. See [progress](progress.md) and [preservation audit](integrated-day8-reference.md).

The architectural refactor is its own milestone. Do not treat it as Day 9 completion.

| Stage | Scope and acceptance |
|---|---|
| Refactor | Independent install/start, typed authenticated APIs, mock/HTTP adapters, original AI behavior and Java handoff |
| Day 9: LLM-powered personalized teaching | Ollama in tutoring, structured context-grounded prompts, explanations/hints/worked examples, language adaptation, confirmed-pattern awareness, bounded timeout/fallback and prompt privacy. Select action before generating; keys and correctness stay outside LLM. |
| Day 10: Adaptive agent integration | Context -> diagnosis -> strategy -> generation; assessment feedback, mastery/misconception interpretation, multi-turn synthetic profiles, observable adaptation and structured decisions. No backend CRUD. |
| Day 11: AI reliability and educational evaluation | Golden cases, math accuracy, teaching relevance, hallucination/injection resistance, malformed-input recovery, privacy/leakage checks and latency/concurrency measurements. |
| Day 12: AI microservice completion | Stable contracts, production configuration, image/readiness/logging/tracing design, deployment guide, mock demo, Java integration and limitations. Ready for backend integration, not the entire product's production launch. |
| After Day 12 | Java backend against contracts, then frontend, then cross-service/educational acceptance tests. |

Before Day 9, study dependency injection, transient graph state versus durable student
records, trusted service boundaries, evidence confidence, optimistic version checks
and deterministic policy/generation separation. Use `scripts/demo_ai.py` to trace the
same student through two independent exercise errors and an adapted teaching decision.

Future backlog: real end-user authentication in Java, policy-calibrated mastery and
misconception resolution, wider authored catalogs, subjects, retrieval, streaming,
teacher/parent experiences and production abuse controls. Do not add these during extraction.
