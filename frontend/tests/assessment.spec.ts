import { test, expect } from "@playwright/test";

test("ambiguous answers consume assignments without progress; unsupported teaching stays unavailable", async ({
  page,
}) => {
  test.skip(
    process.env.LIVE_JAVA !== "1",
    "Requires isolated synthetic Java/Python stack",
  );
  await page.goto("/sign-in?mode=register");
  await page
    .getByLabel("Email address")
    .fill(`assessment-${crypto.randomUUID()}@example.test`);
  await page
    .getByLabel("Password", { exact: true })
    .fill("SyntheticFrontendPassword42!");
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await page.getByRole("button", { name: "Save and start learning" }).click();
  const nav = page.getByRole("navigation", { name: "Student workspace" });
  await nav.getByRole("button", { name: "Subjects", exact: true }).click();
  await page
    .getByRole("button", { name: "Start fractions", exact: true })
    .click();
  const exercise = page
    .locator(".live-exercise-catalog article")
    .filter({ hasText: "Calculate 1/4 + 1/4." });
  await exercise.getByRole("button", { name: "Assign this exercise" }).click();
  await page.getByLabel("Learning action").selectOption("hint");
  await page
    .getByLabel("Your question", { exact: true })
    .fill("Please give one hint for this assigned exercise.");
  await page
    .getByRole("button", { name: "Send question", exact: true })
    .click();
  await expect(page.getByText("Hints used: 1", { exact: true })).toBeVisible();
  await page.getByLabel("Your exercise answer").fill("1/0");
  await page.getByRole("button", { name: "Submit exercise answer" }).click();
  await expect(
    page
      .locator(".live-feedback")
      .getByRole("heading", { name: "Ambiguous", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".live-evidence")).toContainText("Not assessed");
  await expect(page.getByLabel("Your exercise answer")).toHaveCount(0);
  await exercise.getByRole("button", { name: "Assign this exercise" }).click();
  await page.getByLabel("Your exercise answer").fill("3/4");
  await page.getByRole("button", { name: "Submit exercise answer" }).click();
  await expect(
    page
      .locator(".live-feedback")
      .getByRole("heading", { name: "Incorrect", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Hide practice and context" }).click();
  await expect(page.locator(".live-exercise-catalog")).toBeHidden();
  await page.getByRole("button", { name: "Show practice and context" }).click();
  await nav.getByRole("button", { name: "Subjects", exact: true }).click();
  await page
    .getByRole("button", { name: "Start arithmetic", exact: true })
    .click();
  await expect(
    page.getByLabel("Your question", { exact: true }),
  ).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Send question", exact: true }),
  ).toBeDisabled();
  await expect(page.locator(".live-exercise-catalog article")).toHaveCount(1);
  page.once("dialog", (dialog) => dialog.accept());
  await page
    .getByRole("button", { name: "Close learning session", exact: true })
    .click();
  await expect(
    page.getByText("Closed session · read only", { exact: true }),
  ).toBeVisible();
  await expect(page.getByLabel("Your question", { exact: true })).toHaveCount(
    0,
  );
});
