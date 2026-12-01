"""Run a synthetic Day 4 decision without a database, Ollama, or public API.

Usage: python scripts/inspect_tutoring_graph.py
"""

import asyncio
import json
from uuid import uuid4

from mentoros.domains.tutoring.graph.graph import build_tutoring_graph
from mentoros.domains.tutoring.graph.state import TutoringState
from mentoros.domains.tutoring.services.context import ContextRequest, LearningContext


class EmptyDevelopmentContext:
    async def load(self, request: ContextRequest) -> LearningContext:
        """Explicitly absent evidence for the synthetic caller, never a saved student profile."""
        return LearningContext(
            student_id=request.student_id, session_id=request.session_id,
            subject_code=request.subject_code, topic_code=request.topic_code,
        )


async def main() -> None:
    state = TutoringState(
        student_id=uuid4(), session_id=uuid4(), subject_code="math",
        student_message="Help me understand fractions", current_topic_code="fractions",
    )
    graph = build_tutoring_graph(EmptyDevelopmentContext())
    result = TutoringState.model_validate(await graph.ainvoke(state.model_dump()))
    print(json.dumps({
        "mode": "synthetic_decision_only",
        "route": result.route,
        "diagnostic_signal": result.diagnostic_signal,
        "decision": result.decision.model_dump() if result.decision else None,
    }, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
