import { test, expect } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import AxeBuilder from "@axe-core/playwright";

test("landing tells an honest story and interactive map changes context", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", {
      name: "Not just an answer. A way to understand.",
    }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Verified practice" }).click();
  await expect(
    page.getByText("Understanding needs evidence.", { exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Step inside" }).click();
  await expect(page).toHaveURL(/preview/);
  expect(errors).toEqual([]);
});

test("preview separates illustrative actions from real records and retains draft", async ({
  page,
}) => {
  await page.goto("/preview");
  await expect(
    page.getByText("INTERACTIVE DESIGN PREVIEW", { exact: false }),
  ).toBeVisible();
  await page.getByRole("button", { name: "See another perspective" }).click();
  await expect(
    page.getByRole("heading", { name: "A different way to see it." }),
  ).toBeVisible();
  await expect(page.getByRole("status")).toContainText(
    "No AI request was made",
  );
  await page
    .getByRole("textbox", { name: "Your question in the design preview" })
    .fill("Keep this question as a draft");
  await page.getByRole("button", { name: "Try preview composer" }).click();
  await expect(page.getByRole("textbox")).toHaveValue(
    "Keep this question as a draft",
  );
  await expect(page.getByRole("status")).toContainText(
    "does not send messages",
  );
  await page.getByRole("button", { name: "Explore practice" }).click();
  await expect(
    page.getByText("No assignment is created.", { exact: false }),
  ).toBeVisible();
  await page.getByRole("button", { name: "My progress", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Not assessed yet." }),
  ).toBeVisible();
});

test("auth validates input and failure never substitutes a fake account", async ({
  page,
}) => {
  await page.goto("/sign-in?mode=register");
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await expect(
    page.getByText("Enter a valid email address (up to 254 characters)."),
  ).toBeVisible();
  await page.getByLabel("Email address").fill("synthetic@example.test");
  await page
    .getByLabel("Password", { exact: true })
    .fill("SyntheticPassword42!");
  await page.route("http://localhost:8000/api/v1/auth/register", (route) =>
    route.fulfill({
      status: route.request().method() === "OPTIONS" ? 204 : 503,
      contentType: "application/json",
      headers: {
        "Access-Control-Allow-Origin": "http://localhost:3000",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
      },
      body: JSON.stringify({
        error: {
          code: "database_unavailable",
          requestId: "50000000-0000-0000-0000-000000000001",
        },
      }),
    }),
  );
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await expect(page.locator(".auth-card").getByRole("alert")).toContainText(
    "Your learning records are temporarily unavailable.",
  );
  await expect(page.getByLabel("Email address")).toHaveValue(
    "synthetic@example.test",
  );
  await expect(
    page.getByRole("heading", { name: "You’re connected." }),
  ).toHaveCount(0);
  expect(await page.evaluate(() => Object.keys(localStorage))).toEqual([]);
});

test("Java registration, login, logout and refresh use memory-only authentication", async ({
  page,
}) => {
  test.skip(
    process.env.LIVE_JAVA !== "1",
    "Explicit isolated Java integration",
  );
  const email = `frontend-${crypto.randomUUID()}@example.test`;
  await page.goto("/sign-in?mode=register");
  await page.getByLabel("Email address").fill(email);
  await page
    .getByLabel("Password", { exact: true })
    .fill("SyntheticFrontendPassword42!");
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await expect(page).toHaveURL(/learn/);
  await expect(
    page.getByRole("button", { name: "Save and start learning" }),
  ).toBeVisible();
  expect(
    await page.evaluate(() => ({
      local: Object.keys(localStorage),
      session: Object.keys(sessionStorage),
      cookies: document.cookie,
    })),
  ).toEqual({ local: [], session: [], cookies: "" });
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(
    page.getByRole("link", { name: "Sign in", exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Sign in", exact: true }).click();
  await page.getByLabel("Email address").fill(email);
  await page
    .getByLabel("Password", { exact: true })
    .fill("SyntheticFrontendPassword42!");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Save and start learning" }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("link", { name: "Sign in", exact: true }),
  ).toBeVisible();
});

test("leaving sign-in ignores late authentication and makes no protected request", async ({
  page,
}) => {
  let release!: () => void;
  let received!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  const started = new Promise<void>((resolve) => {
    received = resolve;
  });
  let protectedRequests = 0;
  await page.route("http://localhost:8000/api/v1/**", async (route) => {
    const headers = {
      "Access-Control-Allow-Origin": "http://localhost:3000",
      "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type, Authorization",
    };
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers });
      return;
    }
    if (route.request().url().endsWith("/register")) {
      received();
      await held;
      await route.fulfill({
        status: 201,
        headers,
        contentType: "application/json",
        body: JSON.stringify({
          accessToken: "t".repeat(43),
          tokenType: "Bearer",
          expiresIn: 86400,
          user: {
            id: "40000000-0000-0000-0000-000000000001",
            email: "synthetic@example.test",
            createdAt: "2026-12-07T00:00:00Z",
          },
        }),
      });
    } else {
      protectedRequests++;
      await route.fulfill({
        status: 401,
        headers,
        contentType: "application/json",
        body: '{"error":{"code":"unauthorized"}}',
      });
    }
  });
  await page.goto("/sign-in?mode=register");
  await page.getByLabel("Email address").fill("synthetic@example.test");
  await page
    .getByLabel("Password", { exact: true })
    .fill("SyntheticPassword42!");
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await started;
  await page.getByRole("link", { name: "Back to home" }).click();
  await expect(page).toHaveURL("http://localhost:3000/");
  const completed = page.waitForResponse((response) =>
    response.url().endsWith("/auth/register"),
  );
  release();
  await completed;
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve)),
      ),
  );
  expect(protectedRequests).toBe(0);
});

test("prototype surfaces pass automated accessibility scan", async ({
  page,
}) => {
  const findings: { path: string; violations: unknown[] }[] = [];
  for (const path of ["/", "/preview", "/sign-in"]) {
    await page.goto(path);
    await page.evaluate(() => document.fonts.ready);
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    findings.push({
      path,
      violations: result.violations.map((v) => ({
        id: v.id,
        impact: v.impact,
        nodes: v.nodes.map((n) => ({
          target: n.target,
          summary: n.failureSummary,
        })),
      })),
    });
  }
  await mkdir("artifacts", { recursive: true });
  await (
    await import("node:fs/promises")
  ).writeFile(
    "artifacts/accessibility.json",
    JSON.stringify(findings, null, 2),
  );
  expect(findings.flatMap((f) => f.violations)).toEqual([]);
});

for (const viewport of [
  { name: "desktop", width: 1440, height: 1000 },
  { name: "tablet", width: 820, height: 1180 },
  { name: "mobile", width: 390, height: 844 },
]) {
  test(`${viewport.name} visual checkpoint, no overflow and keyboard navigation`, async ({
    page,
  }) => {
    const issues: string[] = [];
    page.on("pageerror", (error) => issues.push(error.message));
    page.on("response", (response) => {
      if (response.status() >= 400)
        issues.push(`${response.status()} ${new URL(response.url()).pathname}`);
    });
    await page.setViewportSize(viewport);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await mkdir("artifacts", { recursive: true });
    for (const [path, file] of [
      ["/", "landing"],
      ["/preview", "workspace"],
    ]) {
      await page.goto(path);
      await page.evaluate(() => document.fonts.ready);
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth,
        ),
      ).toBe(true);
      if (path === "/")
        expect(
          await page
            .locator("h1")
            .evaluate((el) => el.scrollWidth <= el.clientWidth),
        ).toBe(true);
      await page.screenshot({
        path: `artifacts/${file}-${viewport.name}.png`,
        fullPage: true,
        animations: "disabled",
      });
    }
    if (viewport.width < 741) {
      for (let i = 0; i < 7; i++) {
        await page.keyboard.press("Tab");
        expect(
          await page.evaluate(() => {
            const el = document.activeElement;
            if (!(el instanceof HTMLElement)) return true;
            const r = el.getBoundingClientRect();
            return r.right > 0 && r.left < window.innerWidth;
          }),
        ).toBe(true);
      }
      await page
        .getByRole("button", { name: "Open navigation", exact: true })
        .click();
      await expect(
        page.getByRole("dialog", { name: "Learning navigation" }),
      ).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(
        page.getByRole("button", { name: "Open navigation", exact: true }),
      ).toBeFocused();
      await page
        .getByRole("button", { name: "Open navigation", exact: true })
        .click();
      await page.getByRole("button", { name: "Overview", exact: true }).click();
      await expect(
        page.getByRole("heading", {
          name: "A fresh page. Full of possibilities.",
        }),
      ).toBeVisible();
    }
    await page.goto("/");
    await page.keyboard.press("Tab");
    await expect(
      page.getByRole("link", { name: "Skip to content" }),
    ).toBeFocused();
    expect(issues).toEqual([]);
  });
}

test("mobile learning details trap keyboard focus and restore the trigger", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/preview");
  const trigger = page.getByRole("button", { name: "Toggle learning details" });
  await trigger.click();
  const panel = page.getByRole("dialog", { name: "Learning details" });
  await expect(panel).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Close learning details" }),
  ).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(
    panel.getByRole("button", { name: "Explore practice" }),
  ).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(trigger).toBeFocused();
});
