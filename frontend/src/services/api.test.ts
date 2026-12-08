import assert from "node:assert/strict";
import test from "node:test";
import { ApiClient, ApiError } from "./api";
import { validateCredentials, validateProfile } from "../lib/validation";

const token = "t".repeat(43);
const trace = "40000000-0000-0000-0000-000000000001";
const json = (
  body: unknown,
  status = 200,
  headers: Record<string, string> = {},
) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
const credentials = {
  email: "synthetic@example.test",
  password: "SyntheticPassword42!",
};
const user = {
  id: trace,
  email: credentials.email,
  createdAt: "2026-12-07T00:00:00Z",
};
const authResult = {
  accessToken: token,
  tokenType: "Bearer",
  expiresIn: 86400,
  user,
};
const turnResult = {
  persistence: "committed",
  version: 1,
  sessionId: trace,
  submissionId: trace,
  messages: [],
  assessment: null,
  progress: null,
  nextAction: {
    action: "explain",
    reason: "Test recommendation",
    basis: "test",
    assignmentStatus: "recommendation_only",
  },
};

test("an old unauthorized response does not clear a newer account session", async () => {
  let release!: (response: Response) => void;
  let expired = false;
  const client = new ApiClient(
    "http://localhost:8000",
    () =>
      new Promise((resolve) => {
        release = resolve;
      }),
  );
  client.setToken(token);
  client.setUnauthorizedHandler(() => {
    expired = true;
  });
  const old = client.me();
  client.setToken("n".repeat(43));
  release(json({ error: { code: "unauthorized", requestId: trace } }, 401));
  await assert.rejects(old, ApiError);
  assert.equal(client.isAuthenticated, true);
  assert.equal(expired, false);
});

test("wrong no-content mutation status remains an uncertain invalid response", async () => {
  const client = new ApiClient(
    "http://localhost:8000",
    async () => new Response(null, { status: 204 }),
  );
  client.setToken(token);
  await assert.rejects(
    client.assign(trace, { exerciseId: trace, expectedVersion: 0 }),
    (e: unknown) =>
      e instanceof ApiError &&
      e.code === "invalid_response" &&
      e.outcomeUnknown,
  );
});

test("old successful reads are rejected after an account switch", async () => {
  let release!: (response: Response) => void;
  const client = new ApiClient(
    "http://localhost:8000",
    () =>
      new Promise((resolve) => {
        release = resolve;
      }),
  );
  client.setToken(token);
  const old = client.me();
  client.setToken("n".repeat(43));
  release(json(user));
  await assert.rejects(
    old,
    (e: unknown) => e instanceof ApiError && e.status === 401,
  );
  assert.equal(client.isAuthenticated, true);
});

test("leaving the auth page prevents a delayed response from restoring a token", async () => {
  let release!: (response: Response) => void;
  const client = new ApiClient(
    "http://localhost:8000",
    () =>
      new Promise((resolve) => {
        release = resolve;
      }),
  );
  const pending = client.register(credentials);
  client.setToken(null);
  release(json(authResult, 201));
  await assert.rejects(
    pending,
    (error: unknown) => error instanceof ApiError && error.status === 401,
  );
  assert.equal(client.isAuthenticated, false);
});

test("fetch is invoked without the ApiClient receiver required by native browser fetch", async () => {
  const client = new ApiClient("http://localhost:8000", async function (
    this: unknown,
  ) {
    assert.equal(this, undefined);
    return json(user);
  });
  client.setToken(token);
  await client.me();
});

test("protected calls reject without fetching and token stays in instance memory", async () => {
  let calls = 0;
  const client = new ApiClient("http://localhost:8000", async () => {
    calls++;
    return json({});
  });
  await assert.rejects(
    client.profile(),
    (error: unknown) => error instanceof ApiError && error.status === 401,
  );
  assert.equal(calls, 0);
  assert.equal(client.isAuthenticated, false);
  client.setToken(token);
  assert.equal(client.isAuthenticated, true);
  assert.equal(JSON.stringify(client).includes(token), false);
});

test("public login omits credentials/cookies, protected request sends bearer, 401 clears it", async () => {
  const requests: RequestInit[] = [];
  let expired = false;
  const client = new ApiClient(
    "http://localhost:8000",
    async (_input, init) => {
      requests.push(init!);
      return requests.length === 1
        ? json({
            accessToken: token,
            tokenType: "Bearer",
            expiresIn: 86400,
            user: {
              id: trace,
              email: credentials.email,
              createdAt: "2026-12-07T00:00:00Z",
            },
          })
        : json({ error: { code: "unauthorized", requestId: trace } }, 401);
    },
  );
  client.onUnauthorized = () => {
    expired = true;
  };
  await client.login(credentials);
  assert.equal(new Headers(requests[0].headers).has("Authorization"), false);
  assert.equal(requests[0].credentials, "omit");
  await assert.rejects(
    client.me(),
    (error: unknown) => error instanceof ApiError && error.requestId === trace,
  );
  assert.equal(
    new Headers(requests[1].headers).get("Authorization"),
    `Bearer ${token}`,
  );
  assert.equal(expired, true);
  assert.equal(client.isAuthenticated, false);
});

test("unknown server details are sanitized while request ID and rate limit survive", async () => {
  const client = new ApiClient("http://localhost:8000", async () =>
    json(
      {
        error: {
          code: "secret-internal-provider-message",
          requestId: trace,
          detail: "private SQL password",
        },
      },
      429,
      { "Retry-After": "60" },
    ),
  );
  client.setToken(token);
  await assert.rejects(client.dashboard(), (error: unknown) => {
    assert.ok(error instanceof ApiError);
    assert.equal(error.code, "rate_limited");
    assert.equal(error.retryAfter, 60);
    assert.equal(error.requestId, trace);
    assert.doesNotMatch(error.message, /secret|SQL|password/);
    return true;
  });
});

test("lost mutation response never auto retries; caller can explicitly replay exact payload", async () => {
  const bodies: string[] = [];
  const client = new ApiClient(
    "http://localhost:8000",
    async (_input, init) => {
      bodies.push(String(init?.body));
      if (bodies.length === 1) throw new TypeError("private transport detail");
      return json(turnResult);
    },
  );
  client.setToken(token);
  const submission = {
    submissionId: trace,
    expectedVersion: 0,
    message: "Explain fractions.",
    requestedAction: "explain" as const,
  };
  await assert.rejects(
    client.sendMessage(trace, submission),
    (error: unknown) =>
      error instanceof ApiError &&
      error.outcomeUnknown &&
      error.code === "network_error" &&
      !error.message.includes("private"),
  );
  assert.equal(bodies.length, 1);
  await client.sendMessage(trace, submission);
  assert.equal(bodies.length, 2);
  assert.equal(bodies[0], bodies[1]);
});

test("request deadline aborts once and marks mutation outcome uncertain", async () => {
  let count = 0;
  const fetcher: typeof fetch = async (_input, init) =>
    new Promise((_resolve, reject) => {
      count++;
      init?.signal?.addEventListener(
        "abort",
        () => reject(new DOMException("Aborted", "AbortError")),
        { once: true },
      );
    });
  const client = new ApiClient("http://localhost:8000", fetcher, 10);
  await assert.rejects(
    client.register(credentials),
    (error: unknown) =>
      error instanceof ApiError &&
      error.code === "request_timeout" &&
      error.outcomeUnknown,
  );
  assert.equal(count, 1);
});

test("logout clears local authentication even when server cannot be reached", async () => {
  const client = new ApiClient("http://localhost:8000", async () => {
    throw new TypeError("offline");
  });
  client.setToken(token);
  await assert.rejects(client.logout(), ApiError);
  assert.equal(client.isAuthenticated, false);
});

test("malformed JSON, HTML and oversized responses become safe response errors", async () => {
  const responses = [
    new Response("{broken", {
      headers: { "Content-Type": "application/json" },
    }),
    new Response("<script>private</script>", {
      headers: { "Content-Type": "text/html" },
    }),
    json({ private: "not read" }, 200, { "Content-Length": "1048577" }),
  ];
  for (const response of responses) {
    const client = new ApiClient("http://localhost:8000", async () => response);
    client.setToken(token);
    await assert.rejects(
      client.profile(),
      (error: unknown) =>
        error instanceof ApiError &&
        error.code === "invalid_response" &&
        !error.message.includes("private"),
    );
  }
});

test("authentication response rejects malformed token without storing it", async () => {
  const client = new ApiClient("http://localhost:8000", async () =>
    json({ ...authResult, accessToken: "bad" }),
  );
  await assert.rejects(
    client.login(credentials),
    (error: unknown) =>
      error instanceof ApiError && error.code === "invalid_response",
  );
  assert.equal(client.isAuthenticated, false);
});

test("unreadable successful mutation response preserves uncertain commit semantics", async () => {
  const client = new ApiClient(
    "http://localhost:8000",
    async () =>
      new Response("{broken", {
        headers: { "Content-Type": "application/json" },
      }),
  );
  client.setToken(token);
  await assert.rejects(
    client.sendMessage(trace, {
      submissionId: trace,
      expectedVersion: 0,
      message: "Explain fractions",
    }),
    (error: unknown) =>
      error instanceof ApiError &&
      error.code === "invalid_response" &&
      error.outcomeUnknown,
  );
});

test("API origin rejects credentials, paths, queries and fragments", () => {
  for (const origin of [
    "https://user:secret@example.test",
    "https://example.test/path",
    "https://example.test?token=secret",
    "https://example.test#secret",
    "file:///tmp/data",
  ]) {
    assert.throws(() => new ApiClient(origin));
  }
  assert.doesNotThrow(() => new ApiClient("http://localhost:8000/"));
});

test("password validation uses UTF-8 bytes without trimming; profile validates real limits", () => {
  assert.deepEqual(
    validateCredentials("student@example.test", "é".repeat(6)),
    {},
  );
  assert.ok(
    validateCredentials("student@example.test", "é".repeat(37)).password,
  );
  assert.ok(
    validateCredentials("student@example.test", "a".repeat(11)).password,
  );
  assert.deepEqual(
    validateCredentials("student@example.test", " ".repeat(12)),
    {},
  );
  assert.ok(validateCredentials("broken", "a".repeat(12)).email);
  assert.deepEqual(
    validateProfile({
      educationalLevel: null,
      subjectsOfInterest: [],
      learningGoals: "",
    }),
    {},
  );
  assert.ok(validateProfile({ subjectsOfInterest: [" "] }).subjectsOfInterest);
  assert.ok(validateProfile({ learningGoals: "a".repeat(1001) }).learningGoals);
});
