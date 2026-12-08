import { test, expect } from "@playwright/test";
const id = "40000000-0000-0000-0000-000000000001";
const user = {
  id,
  email: "synthetic@example.test",
  createdAt: "2026-12-07T00:00:00Z",
};
const headers = {
  "Access-Control-Allow-Origin": "http://localhost:3000",
  "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization",
};

test("failed account switching clears the previous identity and new credential", async ({
  page,
}) => {
  let logins = 0;
  const profile = {
    userId: id,
    email: user.email,
    educationalLevel: null,
    learningGoals: "",
    learningPreferences: "",
    subjectsOfInterest: [],
    onboardingComplete: true,
    updatedAt: user.createdAt,
  };
  const progress = {
    topics: [],
    totalAttempts: 0,
    correctAttempts: 0,
    incorrectAttempts: 0,
    ambiguousAttempts: 0,
  };
  await page.route("http://localhost:8000/api/v1/**", async (route) => {
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers });
      return;
    }
    const path = new URL(route.request().url()).pathname;
    let body: unknown;
    let status = 200;
    if (path.endsWith("/auth/login")) {
      logins++;
      body = {
        accessToken: (logins === 1 ? "a" : "b").repeat(43),
        tokenType: "Bearer",
        expiresIn: 86400,
        user:
          logins === 1
            ? user
            : {
                ...user,
                id: "40000000-0000-0000-0000-000000000002",
                email: "other@example.test",
              },
      };
    } else if (path.endsWith("/auth/me")) {
      if (logins === 1) body = user;
      else {
        status = 503;
        body = { error: { code: "database_unavailable", requestId: id } };
      }
    } else if (path.endsWith("/dashboard/me"))
      body = {
        profile,
        progress,
        recentSessions: [],
        subjects: [],
        recommendation: null,
      };
    else if (path.endsWith("/teaching/sessions"))
      body = { items: [], nextCursor: null };
    else throw new Error("Unexpected fixture request");
    await route.fulfill({
      status,
      headers,
      contentType: "application/json",
      body: JSON.stringify(body),
    });
  });
  await page.goto("/sign-in");
  await page.getByLabel("Email address").fill(user.email);
  await page
    .getByLabel("Password", { exact: true })
    .fill("SyntheticFrontendPassword42!");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(
    page.getByRole("navigation", { name: "Student workspace" }),
  ).toBeVisible();
  await page.locator(".live-topbar a").click();
  await page.locator('.site-footer a[href="/sign-in"]').click();
  await page.getByLabel("Email address").fill("other@example.test");
  await page
    .getByLabel("Password", { exact: true })
    .fill("SyntheticFrontendPassword42!");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page.locator(".auth-card").getByRole("alert")).toContainText(
    "temporarily unavailable",
  );
  await page.getByRole("link", { name: "Back to home", exact: true }).click();
  await expect(page.locator(".sign-in-link")).toHaveText("Sign in");
});
test("leaving during current-user lookup prevents late navigation", async ({
  page,
}) => {
  let release!: () => void;
  let started!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  const received = new Promise<void>((resolve) => {
    started = resolve;
  });
  await page.route("http://localhost:8000/api/v1/**", async (route) => {
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers });
      return;
    }
    if (route.request().url().endsWith("/auth/register")) {
      await route.fulfill({
        status: 201,
        headers,
        contentType: "application/json",
        body: JSON.stringify({
          accessToken: "t".repeat(43),
          expiresIn: 86400,
          tokenType: "Bearer",
          user,
        }),
      });
      return;
    }
    if (route.request().url().endsWith("/auth/me")) {
      started();
      await held;
      await route.fulfill({
        status: 200,
        headers,
        contentType: "application/json",
        body: JSON.stringify(user),
      });
      return;
    }
    throw new Error(
      "Unexpected protected follow-up after leaving authentication",
    );
  });
  await page.goto("/sign-in?mode=register");
  await page.getByLabel("Email address").fill(user.email);
  await page
    .getByLabel("Password", { exact: true })
    .fill("SyntheticFrontendPassword42!");
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await received;
  await page.getByRole("link", { name: "Back to home", exact: true }).click();
  await expect(page).toHaveURL("http://localhost:3000/");
  const finished = page.waitForResponse((r) => r.url().endsWith("/auth/me"));
  release();
  await finished;
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      ),
  );
  await expect(page).toHaveURL("http://localhost:3000/");
  await expect(page.locator(".sign-in-link")).toHaveText("Sign in");
});
