"""The Day 4 DAG, optionally checkpointed by the session application service."""

from collections.abc import Awaitable, Callable
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from mentoros.core.exceptions import MentorOSError
from mentoros.domains.assessment.schemas import AssessmentRecord
from mentoros.domains.tutoring.graph import nodes
from mentoros.domains.tutoring.graph.routing import route_intent
from mentoros.domains.tutoring.graph.state import TutoringState
from mentoros.domains.tutoring.schemas.decisions import Decision, Route, TeachingAction
from mentoros.domains.tutoring.services.context import ContextLoader


def build_tutoring_graph(
    loader: ContextLoader, *, checkpointer: BaseCheckpointSaver | None = None,
    answer_handler: Callable[[TutoringState], Awaitable[AssessmentRecord]] | None = None,
    memory_handler: Callable[[TutoringState], Awaitable[UUID]] | None = None,
) -> CompiledStateGraph:
    """Inject a read-only loader. Caller owns authorization; use synthetic data for dry runs."""
    async def load(state: TutoringState) -> nodes.StateUpdate:
        return await nodes.load_context(state, loader)

    async def evaluate_answer(state: TutoringState) -> nodes.StateUpdate:
        if answer_handler is None:
            return nodes.assessment_unavailable(state)
        assessment = await answer_handler(state)
        return {
            "route": Route.ANSWER, "assessment": assessment,
            "active_exercise_id": state.active_exercise_id if assessment.result == "ambiguous" else None,
            "decision": Decision(
                action=TeachingAction.FALLBACK, reason="answer_evaluated", status="evaluated",
            ),
        }

    async def update_memory(state: TutoringState) -> nodes.StateUpdate:
        if state.assessment is None or memory_handler is None:
            raise MentorOSError("Memory updates require an evaluated attempt and a memory handler")
        return {"mastery_update_id": await memory_handler(state)}

    graph = StateGraph(TutoringState)
    graph.add_node("load_context", load)
    graph.add_node("diagnose_state", nodes.diagnose_state)
    graph.add_node("select_action", nodes.select_action)
    graph.add_node("assessment_unavailable", nodes.assessment_unavailable)
    graph.add_node("evaluate_answer", evaluate_answer)
    graph.add_node("update_memory", update_memory)
    graph.add_node("unsupported_intent", nodes.unsupported_intent)
    graph.add_edge(START, "load_context")
    graph.add_conditional_edges("load_context", route_intent, {
        Route.CONVERSATION: "diagnose_state",
        Route.ANSWER: "evaluate_answer" if answer_handler is not None else "assessment_unavailable",
        Route.UNSUPPORTED: "unsupported_intent",
    })
    graph.add_edge("diagnose_state", "select_action")
    graph.add_edge("evaluate_answer", "update_memory" if memory_handler is not None else END)
    for terminal in ("select_action", "assessment_unavailable", "unsupported_intent", "update_memory"):
        graph.add_edge(terminal, END)
    return graph.compile(checkpointer=checkpointer)
