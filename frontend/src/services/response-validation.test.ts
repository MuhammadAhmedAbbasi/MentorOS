import assert from "node:assert/strict";
import test from "node:test";
import { validatePublicResponse as valid } from "./response-validation";

const id = "40000000-0000-0000-0000-000000000001";
const date = "2026-12-07T10:30:00Z";
const profile = {
  userId: id,
  email: "synthetic@example.test",
  educationalLevel: null,
  learningGoals: "",
  learningPreferences: "",
  subjectsOfInterest: [],
  onboardingComplete: false,
  updatedAt: date,
};
const progress = {
  totalAttempts: 0,
  correctAttempts: 0,
  incorrectAttempts: 0,
  ambiguousAttempts: 0,
  topics: [],
};
const session = {
  id,
  topicId: id,
  topicCode: "fractions",
  title: "Fractions",
  status: "open",
  version: 0,
  cursor: 1,
  createdAt: date,
  updatedAt: date,
  activeAssignment: null,
};
const nextAction = {
  action: "explain",
  assignmentStatus: "not_committed",
  basis: "authored",
  reason: "A recommendation only",
};
const turn = {
  submissionId: id,
  sessionId: id,
  version: 1,
  messages: [],
  assessment: null,
  progress: null,
  nextAction,
  persistence: "committed",
};

test("public profile validates required fields, nullability, extra fields and formats", () => {
  assert.equal(valid("/api/v1/students/me", "GET", 200, profile), true);
  assert.equal(
    valid("/api/v1/students/me", "GET", 200, {
      ...profile,
      educationalLevel: "Secondary",
    }),
    true,
  );
  for (const bad of [
    { ...profile, email: null },
    { ...profile, updatedAt: "yesterday" },
    { ...profile, userId: "private" },
    { ...profile, answerKey: "secret" },
    { email: "synthetic@example.test" },
  ])
    assert.equal(valid("/api/v1/students/me", "GET", 200, bad), false);
});
test("dashboard validates nested object and nullable recommendation", () => {
  const dashboard = {
    profile,
    progress,
    recentSessions: [],
    subjects: [],
    recommendation: null,
  };
  assert.equal(valid("/api/v1/dashboard/me", "GET", 200, dashboard), true);
  assert.equal(
    valid("/api/v1/dashboard/me", "GET", 200, {
      ...dashboard,
      progress: { ...progress, totalAttempts: "10" },
    }),
    false,
  );
  assert.equal(
    valid("/api/v1/dashboard/me", "GET", 200, {
      ...dashboard,
      profile: { ...profile, onboardingComplete: 1 },
    }),
    false,
  );
});
test("session and turn validators resolve route parameters, query strings and anyOf references", () => {
  assert.equal(
    valid(`/api/v1/teaching/sessions/${id}`, "GET", 200, session),
    true,
  );
  assert.equal(
    valid(`/api/v1/teaching/sessions/${id}/messages`, "POST", 200, turn),
    true,
  );
  assert.equal(
    valid(
      `/api/v1/teaching/sessions/${id}/messages?after=0&limit=20`,
      "GET",
      200,
      { items: [], nextCursor: null },
    ),
    true,
  );
  assert.equal(
    valid(`/api/v1/teaching/sessions/${id}/messages`, "POST", 200, {
      ...turn,
      assessment: { result: "correct" },
    }),
    false,
  );
  assert.equal(
    valid(`/api/v1/teaching/sessions/${id}`, "GET", 200, {
      ...session,
      version: Infinity,
    }),
    false,
  );
  assert.equal(
    valid(`/api/v1/teaching/sessions/${id}`, "GET", 200, {
      ...session,
      version: Number.MAX_SAFE_INTEGER + 1,
    }),
    false,
  );
});
test("catalog arrays validate each item and reject unexpected object shapes", () => {
  const assessment = {
    id,
    topicId: id,
    topicCode: "fractions",
    question: "Calculate 1/2 + 1/2.",
    difficulty: 1,
    hintsAvailable: true,
  };
  assert.equal(
    valid(`/api/v1/assessments?topicId=${id}`, "GET", 200, [assessment]),
    true,
  );
  assert.equal(
    valid("/api/v1/assessments", "GET", 200, [
      { ...assessment, difficulty: 1.5 },
    ]),
    false,
  );
  assert.equal(
    valid("/api/v1/assessments", "GET", 200, { items: [assessment] }),
    false,
  );
});
test("unsupported route, method, status and no-content body fail closed", () => {
  assert.equal(valid("/internal/v1/tutoring/adapt", "POST", 200, {}), false);
  assert.equal(valid("/api/v1/auth/register", "POST", 200, {}), false);
  assert.equal(valid("/api/v1/students/me", "DELETE", 200, profile), false);
  assert.equal(valid("/api/v1/auth/logout", "POST", 204, undefined), true);
  assert.equal(valid("/api/v1/auth/logout", "POST", 204, {}), false);
  assert.equal(valid("/api/v1/students/me", "GET", 401, profile), false);
});

test("committed assessment, authored teaching and active assignments validate fully", () => {
  const assessment = {
    assignmentId: id,
    attemptId: id,
    submissionId: id,
    result: "ambiguous",
    reason: "Unsupported expression",
    evaluatorVersion: "restricted-v1",
  };
  const message = {
    id,
    sequence: 1,
    role: "assistant",
    content: "Consider equal parts.",
    createdAt: date,
    teaching: {
      kind: "explain",
      generationStatus: "authored",
      model: "authored",
      promptVersion: "authored-v1",
      fallbackCode: "",
    },
  };
  assert.equal(
    valid(`/api/v1/assessments/${id}/attempts`, "POST", 200, {
      ...turn,
      assessment,
      messages: [message],
      progress: {
        score: "0.500",
        assessedAttempts: 1,
        policyVersion: "heuristic-v1",
      },
    }),
    true,
  );
  assert.equal(
    valid(`/api/v1/teaching/sessions/${id}/assignments`, "POST", 201, {
      ...session,
      activeAssignment: {
        id,
        exerciseId: id,
        question: "Calculate 1/2 + 1/2.",
        difficulty: 1,
        hintsAvailable: true,
        hintsUsed: 0,
      },
    }),
    true,
  );
  assert.equal(valid("/health", "GET", 200, { status: "ok" }), true);
  assert.equal(valid("/health", "GET", 200, { status: 42 }), false);
});
