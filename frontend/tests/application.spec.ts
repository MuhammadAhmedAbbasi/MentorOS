import { test, expect, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir, writeFile } from "node:fs/promises";

const password = "SyntheticFrontendPassword42!";
async function register(page: Page) {
  const email = `journey-${crypto.randomUUID()}@example.test`;
  await page.goto("/sign-in?mode=register");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  const response = page.waitForResponse(
    (r) =>
      r.url().endsWith("/auth/register") && r.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  const auth = (await (await response).json()) as { accessToken: string };
  await expect(page).toHaveURL(/learn/);
  await expect(
    page.getByRole("button", { name: "Save and start learning" }),
  ).toBeVisible();
  return { email, token: auth.accessToken };
}
async function onboard(page: Page) {
  await page.getByLabel("Educational level").fill("Secondary school");
  await page
    .getByLabel("What would you like to work toward?")
    .fill("Understand equivalent fractions");
  await page.getByLabel("Subjects you are interested in").fill("Mathematics");
  await page.getByRole("button", { name: "Save and start learning" }).click();
  await expect(
    page.getByRole("navigation", { name: "Student workspace" }),
  ).toBeVisible();
}
async function nav(page: Page, name: string) {
  if (
    await page
      .getByRole("button", { name: "Open navigation", exact: true })
      .isVisible()
  )
    await page
      .getByRole("button", { name: "Open navigation", exact: true })
      .click();
  await page
    .getByRole("navigation", { name: "Student workspace" })
    .getByRole("button", { name, exact: true })
    .click();
}
async function start(page: Page) {
  await nav(page, "Subjects");
  await page
    .getByRole("button", { name: "Start fractions", exact: true })
    .click();
  await expect(page.getByLabel("Your question", { exact: true })).toBeVisible();
}
const cors = {
  "Access-Control-Allow-Origin": "http://localhost:3000",
  "Content-Type": "application/json",
};

test("protected application requires authentication", async ({ page }) => {
  await page.goto("/learn");
  await expect(
    page.getByRole("link", { name: "Sign in", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("navigation", { name: "Student workspace" }),
  ).toHaveCount(0);
});

test("real student journey persists profile, authored teaching, assessment and owned history", async ({
  page,
  request,
}) => {
  test.skip(
    process.env.LIVE_JAVA !== "1",
    "Requires isolated synthetic Java/Python/PostgreSQL stack",
  );
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const account = await register(page);
  await onboard(page);
  await expect(
    page.getByText("No conversations yet.", { exact: false }),
  ).toBeVisible();
  await nav(page, "Settings");
  await expect(page.getByLabel("Educational level")).toHaveValue(
    "Secondary school",
  );
  await expect(
    page.getByLabel("What would you like to work toward?"),
  ).toHaveValue("Understand equivalent fractions");
  await page.locator(".live-topbar a").click();
  await page.locator(".sign-in-link").click();
  await expect(
    page.getByRole("navigation", { name: "Student workspace" }),
  ).toBeVisible();
  await start(page);
  await page
    .getByLabel("Your question", { exact: true })
    .fill("Why is one half the same as two quarters?");
  await page
    .getByRole("button", { name: "Send question", exact: true })
    .click();
  await expect(
    page
      .getByLabel("Saved conversation")
      .getByText("Authored teaching", { exact: true }),
  ).toBeVisible();
  await expect(
    page
      .getByRole("status")
      .filter({ hasText: "Your conversation was saved." }),
  ).toBeVisible();
  const exercise = page
    .locator(".live-exercise-catalog article")
    .filter({ hasText: "Calculate 1/2 + 1/3." });
  await exercise.getByRole("button", { name: "Assign this exercise" }).click();
  await page.getByLabel("Your exercise answer").fill("5/6");
  await page.getByRole("button", { name: "Submit exercise answer" }).click();
  await expect(
    page
      .locator(".live-feedback")
      .getByRole("heading", { name: "Correct", exact: true }),
  ).toBeVisible();
  await expect(page.getByLabel("Your exercise answer")).toHaveCount(0);
  await page.getByRole("button", { name: "Refresh saved records" }).click();
  await expect(
    page
      .getByLabel("Saved conversation")
      .getByText("Why is one half the same as two quarters?", { exact: true }),
  ).toBeVisible();
  await nav(page, "My progress");
  await expect(
    page.getByText("heuristic-v1", { exact: false }).first(),
  ).toBeVisible();
  await nav(page, "Learning history");
  await page.locator(".live-session-list").getByRole("button").first().click();
  await expect(
    page.getByLabel("Saved conversation").getByText("5/6", { exact: true }),
  ).toBeVisible();
  await mkdir("artifacts", { recursive: true });
  await page.screenshot({
    path: "artifacts/live-teacher-desktop.png",
    fullPage: true,
  });
  const paths = [
    { tab: "Overview", file: "dashboard" },
    { tab: "My progress", file: "progress" },
    { tab: "Settings", file: "settings" },
    { tab: "Subjects", file: "subjects" },
    { tab: "Assessments", file: "assessments" },
    { tab: "Learning history", file: "history" },
    { tab: "AI Teacher", file: "teacher" },
  ];
  const scans = [];
  for (const step of paths) {
    await nav(page, step.tab);
    const scan = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    scans.push({
      tab: step.tab,
      violations: scan.violations.map((v) => ({
        id: v.id,
        nodes: v.nodes.map((n) => ({
          target: n.target,
          summary: n.failureSummary,
        })),
      })),
    });
    if (step.tab === "Overview")
      await page.screenshot({
        path: "artifacts/live-dashboard-desktop.png",
        fullPage: true,
      });
  }
  await page.setViewportSize({ width: 820, height: 1180 });
  await page.screenshot({
    path: "artifacts/live-teacher-tablet.png",
    fullPage: true,
  });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({
    path: "artifacts/live-teacher-mobile.png",
    fullPage: true,
  });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await nav(page, "Overview");
  await page.screenshot({
    path: "artifacts/live-dashboard-mobile.png",
    fullPage: true,
  });
  await writeFile(
    "artifacts/live-accessibility.json",
    JSON.stringify(scans, null, 2),
  );
  expect(scans.flatMap((s) => s.violations)).toEqual([]);
  const owned = await request.get(
    "http://localhost:8000/api/v1/teaching/sessions",
    { headers: { Authorization: `Bearer ${account.token}` } },
  );
  const sessionId = (await owned.json()).items[0].id as string;
  await nav(page, "Settings");
  await page
    .getByRole("button", { name: "Open navigation", exact: true })
    .click();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  const other = await register(page);
  const foreign = await request.get(
    `http://localhost:8000/api/v1/teaching/sessions/${sessionId}`,
    { headers: { Authorization: `Bearer ${other.token}` } },
  );
  expect(foreign.status()).toBe(404);
  const history = await request.get(
    "http://localhost:8000/api/v1/teaching/sessions",
    { headers: { Authorization: `Bearer ${other.token}` } },
  );
  expect((await history.json()).items).toEqual([]);
  expect(errors).toEqual([]);
});

test("lost committed response replays exact payload; conflicts and outages retain drafts", async ({
  page,
}) => {
  test.skip(process.env.LIVE_JAVA !== "1", "Requires isolated synthetic stack");
  await register(page);
  await onboard(page);
  await start(page);
  let mode: "lost" | "conflict" | "outage" | "rejected" | "normal" = "lost";
  const submissions: string[] = [];
  await page.route(
    "http://localhost:8000/api/v1/teaching/sessions/*/messages",
    async (route) => {
      if (route.request().method() !== "POST") {
        await route.continue();
        return;
      }
      submissions.push(route.request().postData()!);
      if (mode === "lost") {
        mode = "normal";
        const committed = await route.fetch();
        expect(committed.ok()).toBe(true);
        await route.abort("failed");
      } else if (
        mode === "conflict" ||
        mode === "outage" ||
        mode === "rejected"
      ) {
        const status =
          mode === "conflict" ? 409 : mode === "rejected" ? 422 : 503;
        const code =
          mode === "conflict"
            ? "stale_version"
            : mode === "rejected"
              ? "invalid_request"
              : "ai_unavailable";
        mode = "normal";
        await route.fulfill({
          status,
          headers: cors,
          body: JSON.stringify({
            error: { code, requestId: "50000000-0000-0000-0000-000000000001" },
          }),
        });
      } else await route.continue();
    },
  );
  const draft = page.getByLabel("Your question", { exact: true });
  await draft.fill("Explain equivalent fractions.");
  await page
    .getByRole("button", { name: "Send question", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Retry same submission" }),
  ).toBeVisible();
  await expect(draft).toHaveValue("Explain equivalent fractions.");
  await page.getByRole("button", { name: "Retry same submission" }).click();
  await expect(draft).toHaveValue("");
  expect(submissions[0]).toBe(submissions[1]);
  await expect(
    page
      .getByLabel("Saved conversation")
      .getByText("Explain equivalent fractions.", { exact: true }),
  ).toHaveCount(1);
  mode = "conflict";
  await draft.fill("Keep this question after a conflict.");
  await page
    .getByRole("button", { name: "Send question", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Reload current state" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Reload current state" }).click();
  await expect(draft).toHaveValue("Keep this question after a conflict.");
  await page
    .getByRole("button", { name: "Send question", exact: true })
    .click();
  await expect(draft).toHaveValue("");
  expect(JSON.parse(submissions[2]).submissionId).not.toBe(
    JSON.parse(submissions[3]).submissionId,
  );
  mode = "outage";
  await draft.fill("Keep this question during an outage.");
  await page
    .getByRole("button", { name: "Send question", exact: true })
    .click();
  await expect(
    page
      .getByRole("alert")
      .filter({ hasText: "Teaching is temporarily unavailable" }),
  ).toBeVisible();
  await expect(draft).toHaveValue("Keep this question during an outage.");
  await page.getByRole("button", { name: "Retry same submission" }).click();
  await expect(draft).toHaveValue("");
  expect(submissions[4]).toBe(submissions[5]);
  mode = "rejected";
  await draft.fill("A rejected request can be corrected.");
  await page
    .getByRole("button", { name: "Send question", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Retry same submission" }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Reload current state" }).click();
  await expect(draft).toHaveValue("A rejected request can be corrected.");
  await draft.fill("This unsent question survives a refresh.");
  await page.getByRole("button", { name: "Refresh saved records" }).click();
  await expect(draft).toHaveValue("This unsent question survives a refresh.");
  await page.route("http://localhost:8000/api/v1/dashboard/me", (route) =>
    route.fulfill({
      status: 401,
      headers: cors,
      body: JSON.stringify({
        error: {
          code: "unauthorized",
          requestId: "50000000-0000-0000-0000-000000000001",
        },
      }),
    }),
  );
  await nav(page, "Overview");
  await page.getByRole("button", { name: "Refresh saved records" }).click();
  await expect(
    page.getByRole("heading", { name: "Your session has ended." }),
  ).toBeVisible();
  await expect(page.getByLabel("Saved conversation")).toHaveCount(0);
});
