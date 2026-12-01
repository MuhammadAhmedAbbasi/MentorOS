"""Only explicit intent routes an answer; numeric messages remain conversation turns."""

from mentoros_ai.agent.state import TutoringState
from mentoros_ai.contracts.decisions import Intent, Route


def route_intent(state: TutoringState) -> Route:
    if state.intent == Intent.ANSWER:
        return Route.ANSWER
    if state.intent in {Intent.QUESTION, Intent.CLARIFICATION}:
        return Route.CONVERSATION
    return Route.UNSUPPORTED
