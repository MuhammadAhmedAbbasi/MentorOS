"""Only explicit intent routes an answer; numeric messages remain conversation turns."""

from mentoros.domains.tutoring.graph.state import TutoringState
from mentoros.domains.tutoring.schemas.decisions import Intent, Route


def route_intent(state: TutoringState) -> Route:
    if state.intent == Intent.ANSWER:
        return Route.ANSWER
    if state.intent in {Intent.QUESTION, Intent.CLARIFICATION}:
        return Route.CONVERSATION
    return Route.UNSUPPORTED
