"""Real-service concurrency and post-AI transaction rollback checks on disposable data."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any
from uuid import UUID, uuid4


def verify_integrity(base: str, request: Callable[..., tuple[int, Any]],
                     sql: Callable[[str], str]) -> None:
    """Verify atomicity without mocked AI; caller owns the isolated PostgreSQL database."""
    status, account = request(base, "/api/v1/auth/register", "POST",
                              {"email": f"integrity-{uuid4()}@example.test",
                               "password": "SyntheticIntegrityPassword42!"})
    assert status == 201, "Integrity account registration failed"
    token = account["accessToken"]
    student = str(UUID(account["user"]["id"]))

    def call(path: str, method: str = "GET", body: dict[str, Any] | None = None,
             expected: int = 200) -> Any:
        code, result = request(base, path, method, body, token)
        assert code == expected, f"Integrity smoke {method} {path}: expected {expected}, got {code}"
        return result

    subjects = call("/api/v1/subjects")
    math = next(item for item in subjects if item["code"] == "math")
    topics = call(f"/api/v1/subjects/{math['id']}/topics")
    fractions = next(item for item in topics if item["code"] == "fractions")
    algebra = next(item for item in topics if item["code"] == "basic_algebra")

    def create(topic: dict[str, Any]) -> dict[str, Any]:
        return call("/api/v1/teaching/sessions", "POST", {"topicId": topic["id"]}, expected=201)

    def concurrent(calls: list[tuple[str, dict[str, Any]]]) -> list[tuple[int, Any]]:
        barrier = Barrier(len(calls))

        def send(item: tuple[str, dict[str, Any]]) -> tuple[int, Any]:
            barrier.wait(timeout=10)
            return request(base, item[0], "POST", item[1], token)

        with ThreadPoolExecutor(max_workers=len(calls)) as pool:
            return list(pool.map(send, calls))

    session = create(fractions)
    root = f"/api/v1/teaching/sessions/{session['id']}"
    same = {"submissionId": str(uuid4()), "expectedVersion": session["version"],
            "message": "Explain fraction addition using equal-sized parts."}
    identical = concurrent([(root + "/messages", same), (root + "/messages", same)])
    assert [item[0] for item in identical] == [200, 200], "Concurrent identical replay failed"
    assert identical[0][1] == identical[1][1], "Identical replay returned different committed turns"
    assert len(call(root + "/messages")["items"]) == 2
    version = identical[0][1]["version"]
    competing = concurrent([
        (root + "/messages", {"submissionId": str(uuid4()), "expectedVersion": version,
                              "message": "Explain equivalent fractions."}),
        (root + "/messages", {"submissionId": str(uuid4()), "expectedVersion": version,
                              "message": "Explain why denominators stay the same."}),
    ])
    assert sorted(item[0] for item in competing) == [200, 409], "Concurrent stale turns both committed"
    assert len(call(root + "/messages")["items"]) == 4
    assert call(root)["version"] == version + 1

    left, right = create(fractions), create(algebra)
    shared_submission = str(uuid4())
    cross_session = concurrent([
        (f"/api/v1/teaching/sessions/{left['id']}/messages",
         {"submissionId": shared_submission, "expectedVersion": left["version"],
          "message": "Explain fractions."}),
        (f"/api/v1/teaching/sessions/{right['id']}/messages",
         {"submissionId": shared_submission, "expectedVersion": right["version"],
          "message": "Explain distribution."}),
    ])
    assert sorted(item[0] for item in cross_session) == [200, 409], "Cross-session submission conflict failed"
    sizes = [len(call(f"/api/v1/teaching/sessions/{item['id']}/messages")["items"])
             for item in (left, right)]
    assert sorted(sizes) == [0, 2], "Conflicting submission left partial history"
    assert sql(f"SELECT count(*) FROM turn_submission WHERE student_id='{student}'::uuid "
               f"AND submission_id='{shared_submission}'::uuid;").strip() == "1"

    rollback = create(fractions)
    rollback_root = f"/api/v1/teaching/sessions/{rollback['id']}"
    exercises = call(f"/api/v1/assessments?topicId={fractions['id']}")
    exercise = next(item for item in exercises if "1/2 + 1/3" in item["question"])
    assigned = call(rollback_root + "/assignments", "POST",
                    {"exerciseId": exercise["id"], "expectedVersion": rollback["version"]}, expected=201)
    assignment = assigned["activeAssignment"]
    answer = {"sessionId": rollback["id"], "assignmentId": assignment["id"],
              "submissionId": str(uuid4()), "expectedVersion": assigned["version"], "answer": "2/5"}
    answer_path = f"/api/v1/assessments/{exercise['id']}/attempts"
    rollback_id = str(UUID(rollback["id"]))

    def evidence_state() -> str:
        return sql(f"""SELECT json_build_object(
          'attempts',(SELECT count(*) FROM assessment_attempt WHERE student_id='{student}'::uuid),
          'audits',(SELECT count(*) FROM mastery_audit a JOIN assessment_attempt b ON b.id=a.attempt_id
                   WHERE b.student_id='{student}'::uuid),
          'observations',(SELECT count(*) FROM misconception_observation WHERE student_id='{student}'::uuid),
          'events',(SELECT count(*) FROM learning_event WHERE student_id='{student}'::uuid),
          'submissions',(SELECT count(*) FROM turn_submission WHERE student_id='{student}'::uuid),
          'revision',(SELECT version FROM student_learning_revision WHERE student_id='{student}'::uuid),
          'score',(SELECT score FROM student_mastery WHERE student_id='{student}'::uuid
                   AND topic_id='{fractions['id']}'::uuid),
          'mastery_count',(SELECT attempts_count FROM student_mastery WHERE student_id='{student}'::uuid
                          AND topic_id='{fractions['id']}'::uuid),
          'session_version',(SELECT version FROM teaching_session WHERE id='{rollback_id}'::uuid),
          'history',(SELECT count(*) FROM conversation_message WHERE session_id='{rollback_id}'::uuid)
        );""").strip()

    before = evidence_state()
    function_name = "day14_fail_" + uuid4().hex
    trigger_name = function_name + "_trigger"
    try:
        # The only fault-injected rows are this freshly registered synthetic student's.
        sql(f"""CREATE FUNCTION {function_name}() RETURNS trigger LANGUAGE plpgsql AS $$
          BEGIN RAISE EXCEPTION 'synthetic rollback verification'; RETURN NEW; END;
        $$;
        CREATE TRIGGER {trigger_name} BEFORE INSERT ON turn_submission FOR EACH ROW
          WHEN (NEW.student_id='{student}'::uuid) EXECUTE FUNCTION {function_name}();""")
        failed = call(answer_path, "POST", answer, expected=500)
        assert failed["error"]["code"] == "internal_error"
        assert "synthetic rollback" not in str(failed), "Database exception leaked into public error"
    finally:
        sql(f"DROP TRIGGER IF EXISTS {trigger_name} ON turn_submission; "
            f"DROP FUNCTION IF EXISTS {function_name}();")
    assert evidence_state() == before, "Post-AI failure did not roll back all owned learning state"
    assert call(rollback_root + "/messages")["items"] == []
    unchanged = call(rollback_root)
    assert unchanged["version"] == assigned["version"]
    assert unchanged["activeAssignment"] == assignment
    recovered = call(answer_path, "POST", answer)
    assert recovered["assessment"]["result"] == "incorrect"
    assert recovered["progress"]["assessedAttempts"] == 1
    assert len(call(rollback_root + "/messages")["items"]) == 2
    assert call(answer_path, "POST", answer) == recovered
    assert sql(f"SELECT count(*) FROM assessment_attempt WHERE student_id='{student}'::uuid;").strip() == "1"
    assert sql(f"SELECT count(*) FROM mastery_audit a JOIN assessment_attempt b ON b.id=a.attempt_id "
               f"WHERE b.student_id='{student}'::uuid;").strip() == "1"
    assert sql(f"SELECT count(*) FROM misconception_observation WHERE student_id='{student}'::uuid;").strip() == "1"
    assert sql(f"SELECT count(*) FROM learning_event WHERE student_id='{student}'::uuid;").strip() == "3"
    assert sql(f"SELECT version FROM student_learning_revision WHERE student_id='{student}'::uuid;").strip() == "1"
