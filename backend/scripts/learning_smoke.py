"""Real Java/Python/PostgreSQL student journey; no mock model or fake AI responses.

The caller owns application lifecycle. Returned tokens are private runtime state and
must never be printed or persisted into reports.
"""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from typing import Any
from uuid import uuid4


def verify_learning(base: str, request: Callable[..., tuple[int, Any]],
                    samples: dict[str, Any] | None = None) -> dict[str, Any]:
    """Exercise ownership, authored teaching, evidence, replay and bounded history."""
    token: str | None = None

    def call(path: str, method: str = "GET", body: dict[str, Any] | None = None,
             *, expected: int = 200, as_token: str | None = None) -> Any:
        status, result = request(base, path, method, body, as_token if as_token else token)
        code = result.get("error", {}).get("code") if isinstance(result, dict) else None
        assert status == expected, f"Learning smoke {method} {path}: expected {expected}, got {status}; code={code}"
        safe_projection(result)
        return result

    def safe_projection(value: Any) -> None:
        private_fields = {
            "reference_expression", "referenceExpression", "error_patterns", "errorPatterns",
            "internal_evaluation", "internalEvaluation", "candidate_observations",
            "candidateObservations", "event_proposals", "eventProposals", "misconception_codes",
            "misconceptionCodes", "misconception_analysis", "misconceptionAnalysis", "password_hash",
            "passwordHash", "token_hash", "tokenHash", "assessment_input", "assessmentInput",
            "snapshot_version", "snapshotVersion", "verified_observations", "verifiedObservations",
        }
        if isinstance(value, dict):
            assert not (private_fields & value.keys()), "Internal fields leaked into public learning response"
            for item in value.values():
                safe_projection(item)
        elif isinstance(value, list):
            for item in value:
                safe_projection(item)

    password = "SyntheticLearningPassword42!"
    account = call("/api/v1/auth/register", "POST",
                   {"email": f"learning-{uuid4()}@example.test", "password": password}, expected=201)
    token = account["accessToken"]
    user_id = account["user"]["id"]
    subjects = call("/api/v1/subjects")
    math = next(subject for subject in subjects if subject["code"] == "math")
    topics = call(f"/api/v1/subjects/{math['id']}/topics")
    fractions = next(topic for topic in topics if topic["code"] == "fractions")
    arithmetic = next(topic for topic in topics if topic["code"] == "arithmetic")
    assert fractions["teachingSupported"] is True
    assert arithmetic["teachingSupported"] is False
    exercises = call(f"/api/v1/assessments?topicId={fractions['id']}")
    assert len(exercises) >= 3, "Authored fractions bank is incomplete"
    first = next(item for item in exercises if "1/2 + 1/3" in item["question"])
    second = next(item for item in exercises if "2/3 + 1/4" in item["question"])
    third = next(item for item in exercises if "1/4 + 1/4" in item["question"])
    assert call(f"/api/v1/assessments/{first['id']}") == first
    progress = call("/api/v1/progress/me")
    assert progress["totalAttempts"] == 0 and not progress["topics"]

    session = call("/api/v1/teaching/sessions", "POST",
                   {"topicId": fractions["id"], "title": "Synthetic fractions journey"}, expected=201)
    session_id = session["id"]
    root = f"/api/v1/teaching/sessions/{session_id}"
    version = session["version"]
    assert call(root)["id"] == session_id

    def post_message(text: str, action: str | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
        nonlocal version
        payload: dict[str, Any] = {"submissionId": str(uuid4()), "expectedVersion": version,
                                   "message": text}
        if action:
            payload["requestedAction"] = action
        result = call(root + "/messages", "POST", payload)
        assert result["persistence"] == "committed"
        assert result["version"] == version + 1
        assert len(result["messages"]) == 2
        assert [message["role"] for message in result["messages"]] == ["student", "assistant"]
        assert result["assessment"] is None and result["progress"] is None
        assert result["nextAction"]["assignmentStatus"] == "recommendation_only"
        version = result["version"]
        return payload, result

    original_payload, original_result = post_message("Explain how to add fractions.")
    source = original_result["messages"][1]["teaching"]
    assert source["generationStatus"] == "fallback"
    assert source["model"] == "authored-fractions-v1"
    assert source["promptVersion"] == "day12-authored-v1"
    assert source["fallbackCode"] == "authored_safe_content"
    assert len(call(root + "/messages")["items"]) == 2
    assert call("/api/v1/progress/me")["totalAttempts"] == 0
    assert call(root + "/messages", "POST", original_payload) == original_result
    assert len(call(root + "/messages")["items"]) == 2
    changed_payload = {**original_payload, "message": "Conflicting replay"}
    call(root + "/messages", "POST", changed_payload, expected=409)
    call(root + "/messages", "POST", {"submissionId": str(uuid4()), "expectedVersion": version - 1,
                                      "message": "Stale request"}, expected=409)

    def assign(exercise: dict[str, Any]) -> dict[str, Any]:
        nonlocal version
        assigned_session = call(root + "/assignments", "POST",
                                {"exerciseId": exercise["id"], "expectedVersion": version}, expected=201)
        assert assigned_session["version"] == version + 1
        version = assigned_session["version"]
        assert assigned_session["activeAssignment"]["exerciseId"] == exercise["id"]
        return assigned_session["activeAssignment"]

    def answer(exercise: dict[str, Any], assignment: dict[str, Any], text: str,
               expected_outcome: str, expected_count: int) -> tuple[dict[str, Any], dict[str, Any]]:
        nonlocal version
        payload = {"sessionId": session_id, "assignmentId": assignment["id"],
                   "submissionId": str(uuid4()), "expectedVersion": version, "answer": text}
        result = call(f"/api/v1/assessments/{exercise['id']}/attempts", "POST", payload)
        assert result["persistence"] == "committed"
        assert result["assessment"]["result"] == expected_outcome
        assert result["assessment"]["evaluatorVersion"] == "restricted-sympy-v1"
        assert result["progress"]["assessedAttempts"] == expected_count
        assert result["progress"]["policyVersion"] == "heuristic-v1"
        assert result["version"] == version + 1
        version = result["version"]
        assert call(root)["activeAssignment"] is None
        return payload, result

    first_assignment = assign(first)
    if samples is not None:
        samples["SessionView"] = call(root)
        samples["AssignmentView"] = first_assignment
    post_message("Please give me a hint.", "hint")
    assert call(root)["activeAssignment"]["hintsUsed"] == 1
    answer_payload, answer_result = answer(first, first_assignment, "2/5", "incorrect", 1)
    if samples is not None:
        samples["TurnResult"] = answer_result
        samples["AssessmentResult"] = answer_result["assessment"]
        samples["MessageView"] = answer_result["messages"][0]
    assert Decimal(answer_result["progress"]["score"]) == Decimal(0)
    assert call(f"/api/v1/assessments/{first['id']}/attempts", "POST", answer_payload) == answer_result
    progress = call("/api/v1/progress/me")
    assert progress["totalAttempts"] == 1 and progress["incorrectAttempts"] == 1
    assert progress["topics"][0]["assessedAttempts"] == 1

    second_assignment = assign(second)
    answer(second, second_assignment, "3/7", "incorrect", 2)
    progress = call("/api/v1/progress/me")
    assert progress["incorrectAttempts"] == 2 and progress["topics"][0]["assessedAttempts"] == 2
    # Confirmed evidence can influence the next deterministic action but remains private.
    _, adapted = post_message("Help me understand the repeated difficulty.")
    assert adapted["nextAction"]["assignmentStatus"] == "recommendation_only"
    assert adapted["nextAction"]["action"] == "worked_example"
    assert adapted["messages"][1]["teaching"]["kind"] == "worked_example"
    third_assignment = assign(third)
    _, correct = answer(third, third_assignment, "1/2", "correct", 3)
    correct_score = Decimal(correct["progress"]["score"])
    assert correct_score > Decimal(0)

    ambiguous_assignment = assign(third)
    _, ambiguous = answer(third, ambiguous_assignment, "sqrt(2)", "ambiguous", 3)
    assert Decimal(ambiguous["progress"]["score"]) == correct_score
    progress = call("/api/v1/progress/me")
    assert (progress["totalAttempts"], progress["correctAttempts"], progress["incorrectAttempts"],
            progress["ambiguousAttempts"]) == (4, 1, 2, 1)
    assert progress["topics"][0]["assessedAttempts"] == 3

    outsider = call("/api/v1/auth/register", "POST",
                    {"email": f"other-{uuid4()}@example.test", "password": password}, expected=201)
    other_token = outsider["accessToken"]
    for path in (root, root + "/messages"):
        call(path, expected=404, as_token=other_token)
    call(root + "/assignments", "POST", {"exerciseId": first["id"], "expectedVersion": version},
         expected=404, as_token=other_token)
    call(root + "/messages", "POST", {"submissionId": str(uuid4()), "expectedVersion": version,
                                      "message": "Foreign session write"}, expected=404, as_token=other_token)
    call(f"/api/v1/assessments/{first['id']}/attempts", "POST",
         {"sessionId": session_id, "assignmentId": first_assignment["id"], "submissionId": str(uuid4()),
          "expectedVersion": version, "answer": "2/5"}, expected=404, as_token=other_token)
    assert call("/api/v1/progress/me", as_token=other_token)["totalAttempts"] == 0
    assert not call("/api/v1/dashboard/me", as_token=other_token)["recentSessions"]

    message_ids: list[str] = []
    cursor = 0
    for _ in range(50):
        page = call(root + f"/messages?limit=1&after={cursor}")
        assert len(page["items"]) <= 1
        message_ids.extend(item["id"] for item in page["items"])
        if page["nextCursor"] is None:
            break
        assert page["nextCursor"] > cursor
        cursor = page["nextCursor"]
    else:
        raise AssertionError("Message pagination did not terminate within50 pages")
    assert len(message_ids) == len(set(message_ids)) == 14
    dashboard = call("/api/v1/dashboard/me")
    assert dashboard["profile"]["userId"] == user_id
    assert dashboard["progress"] == progress
    assert dashboard["recentSessions"][0]["id"] == session_id
    assert dashboard["recommendation"] is None
    sessions = call("/api/v1/teaching/sessions?limit=1")
    assert sessions["items"][0]["id"] == session_id

    closed = call(root + "/close", "POST", {"expectedVersion": version})
    assert closed["status"] == "closed" and closed["version"] == version + 1
    call(root + "/messages", "POST", {"submissionId": str(uuid4()), "expectedVersion": closed["version"],
                                      "message": "Closed session write"}, expected=409)
    unsupported = call("/api/v1/teaching/sessions", "POST", {"topicId": arithmetic["id"]}, expected=201)
    unavailable = call(f"/api/v1/teaching/sessions/{unsupported['id']}/messages", "POST",
                       {"submissionId": str(uuid4()), "expectedVersion": unsupported["version"],
                        "message": "Please explain arithmetic."})
    unsupported_source = unavailable["messages"][1]["teaching"]
    assert unsupported_source["generationStatus"] == "unavailable"
    assert unsupported_source["fallbackCode"] == "unsupported_action"
    active = call("/api/v1/teaching/sessions", "POST", {"topicId": fractions["id"]}, expected=201)
    final_progress = call("/api/v1/progress/me")
    fraction_progress = next(item for item in final_progress["topics"] if item["topicCode"] == "fractions")
    assert fraction_progress["assessedAttempts"] == 3
    if samples is not None:
        samples["ConversationTurn"] = original_result
        samples["ClosedSession"] = closed
        samples["AuthoredMessage"] = original_result["messages"][1]
        samples["DashboardView"] = call("/api/v1/dashboard/me")
    return {"token": token, "userId": user_id, "sessionId": session_id,
            "activeSessionId": active["id"], "activeVersion": active["version"],
            "historyCount": len(message_ids), "masteryCount": 3,
            "progressScore": str(correct_score), "totalAttempts": 4}
