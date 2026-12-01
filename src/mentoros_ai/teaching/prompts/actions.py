"""Action-specific requirements are trusted static prompt text."""

from mentoros_ai.contracts.decisions import TeachingAction

ACTION_INSTRUCTIONS = {
    TeachingAction.EXPLAIN: (
        "Explain the current concept in a few clear steps, matching the supplied mastery. "
        "Use simple language and a small example only when you can state it reliably."
    ),
    TeachingAction.HINT: (
        "Give one incremental next step for the supplied active exercise. Never give its "
        "complete answer or full solution. If no exact exercise question is supplied, say "
        "you need its question before giving an exercise-specific hint."
    ),
    TeachingAction.WORKED_EXAMPLE: (
        "Give a concise step-by-step example illustrating the relevant topic and confirmed "
        "response pattern, without asserting why the learner made an earlier error."
    ),
    TeachingAction.REVIEW_PREREQUISITE: (
        "Teach the listed weak prerequisite first, explain how it supports the current "
        "topic, and ask the learner to try one small next step."
    ),
    TeachingAction.PRACTICE: (
        "Offer one clearly labelled ungraded practice prompt. Do not describe it as assigned, "
        "authoritative, or automatically graded; do not include its answer."
    ),
    TeachingAction.DIAGNOSE: (
        "Ask one friendly diagnostic question that reveals the learner's current idea. "
        "Do not claim that unknown mastery is low mastery."
    ),
}
