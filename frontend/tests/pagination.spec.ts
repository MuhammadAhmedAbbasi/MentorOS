import { test, expect } from "@playwright/test";
test("session and conversation feeds load further pages without duplicates", async ({
  page,
  request,
}) => {
  test.skip(
    process.env.LIVE_JAVA !== "1",
    "Requires isolated synthetic Java stack",
  );
  await page.goto("/sign-in?mode=register");
  await page
    .getByLabel("Email address")
    .fill(`pages-${crypto.randomUUID()}@example.test`);
  await page
    .getByLabel("Password", { exact: true })
    .fill("SyntheticFrontendPassword42!");
  const registration = page.waitForResponse(
    (r) =>
      r.url().endsWith("/auth/register") && r.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  const auth = await (await registration).json();
  await page.getByRole("button", { name: "Save and start learning" }).click();
  await expect(
    page.getByRole("navigation", { name: "Student workspace" }),
  ).toBeVisible();
  const headers = { Authorization: `Bearer ${auth.accessToken}` };
  const origin = "http://localhost:8000/api/v1";
  let sessionId = "";
  for (let i = 0; i < 22; i++) {
    const response = await request.post(`${origin}/teaching/sessions`, {
      headers,
      data: {
        topicId: "20000000-0000-0000-0000-000000000001",
        title: `Paging session ${i + 1}`,
      },
    });
    expect(response.status()).toBe(201);
    if (i === 0) sessionId = (await response.json()).id;
  }
  for (let i = 0; i < 11; i++) {
    const response = await request.post(
      `${origin}/teaching/sessions/${sessionId}/messages`,
      {
        headers,
        data: {
          submissionId: crypto.randomUUID(),
          expectedVersion: i,
          message: `Explain equivalent fractions, question ${i + 1}.`,
          requestedAction: "explain",
        },
      },
    );
    expect(response.status()).toBe(200);
  }
  await page.getByRole("button", { name: "Refresh saved records" }).click();
  await page
    .getByRole("navigation", { name: "Student workspace" })
    .getByRole("button", { name: "Learning history", exact: true })
    .click();
  await expect(page.locator(".live-session-list>button")).toHaveCount(20);
  await page.getByRole("button", { name: "Load more sessions" }).click();
  await expect(page.locator(".live-session-list>button")).toHaveCount(22);
  await page
    .getByRole("button", { name: "Paging session 1", exact: false })
    .first()
    .click();
  await expect(page.locator(".live-message")).toHaveCount(20);
  await page.getByRole("button", { name: "Load more messages" }).click();
  await expect(page.locator(".live-message")).toHaveCount(22);
  await expect(
    page
      .getByLabel("Saved conversation")
      .getByText("Explain equivalent fractions, question 11.", { exact: true }),
  ).toHaveCount(1);
});
