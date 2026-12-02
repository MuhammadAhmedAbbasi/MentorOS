"""The original Day 4 DAG; stateless execution and optional learning proposals."""

from collections.abc import Awaitable, Callable

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from mentoros_ai.agent import nodes
from mentoros_ai.agent.routing import route_intent
from mentoros_ai.agent.state import TutoringState
from mentoros_ai.assessment.schemas import AssessmentRecord
from mentoros_ai.contracts.context import ContextLoader
from mentoros_ai.contracts.decisions import Decision, Route, TeachingAction
from mentoros_ai.contracts.learning_events import EventProposal
from mentoros_ai.contracts.tutoring import TeachingContent
from mentoros_ai.core.exceptions import MentorOSError


def build_tutoring_graph(
    loader: ContextLoader, *,
    answer_handler: Callable[[TutoringState], Awaitable[AssessmentRecord]] | None = None,
    memory_handler: Callable[[TutoringState], Awaitable[tuple[EventProposal, ...]]] | None = None,
    generation_handler: Callable[[TutoringState], Awaitable[TeachingContent]] | None = None,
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
            raise MentorOSError("Learning proposals require evaluation and a proposal handler")
        return {"event_proposals": await memory_handler(state)}

    async def generate_teaching_response(state: TutoringState) -> nodes.StateUpdate:
        if state.decision is None or generation_handler is None:
            raise MentorOSError("Teaching generation requires a selected action")
        return {"teaching_response": await generation_handler(state)}

    graph = StateGraph(TutoringState)
    graph.add_node("load_context", load)
    graph.add_node("diagnose_state", nodes.diagnose_state)
    graph.add_node("select_action", nodes.select_action)
    graph.add_node("assessment_unavailable", nodes.assessment_unavailable)
    graph.add_node("evaluate_answer", evaluate_answer)
    graph.add_node("update_memory", update_memory)
    graph.add_node("unsupported_intent", nodes.unsupported_intent)
    if generation_handler is not None:
        graph.add_node("generate_teaching_response", generate_teaching_response)
    graph.add_edge(START, "load_context")
    graph.add_conditional_edges("load_context", route_intent, {
        Route.CONVERSATION: "diagnose_state",
        Route.ANSWER: "evaluate_answer" if answer_handler is not None else "assessment_unavailable",
        Route.UNSUPPORTED: "unsupported_intent",
    })
    graph.add_edge("diagnose_state", "select_action")
    graph.add_edge(
        "select_action", "generate_teaching_response" if generation_handler is not None else END,
    )
    if generation_handler is not None:
        graph.add_edge("generate_teaching_response", END)
    graph.add_edge("evaluate_answer", "update_memory" if memory_handler is not None else END)
    for terminal in ("assessment_unavailable", "unsupported_intent", "update_memory"):
        graph.add_edge(terminal, END)
    return graph.compile()
