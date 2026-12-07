import { expect, test, type Page } from "@playwright/test";

const SHOTS = "../../docs/images";

async function onboard(page: Page, shot = false) {
  await page.goto("/");
  await page.getByRole("button", { name: "Create a new account" }).click();
  await page.getByLabel("Email").fill(`u${Date.now()}@test.io`);
  await page.getByLabel("Password").fill("password123");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByRole("button", { name: "Finish setup" }).click();
  await expect(page.getByRole("heading", { name: "Job inbox" })).toBeVisible();
  await page.getByRole("button", { name: "Find new jobs" }).click();
  await expect(page.getByRole("link", { name: "Review draft" }).first()).toBeVisible();
  if (shot) await page.screenshot({ path: `${SHOTS}/01-inbox.png` });
}

async function openDraft(page: Page) {
  await page.getByRole("link", { name: "Review draft" }).first().click();
  await expect(page.getByRole("heading", { name: "Draft", exact: true })).toBeVisible();
}

test("onboarding shows ranked jobs", async ({ page }) => {
  await onboard(page, true);
  await expect(page.getByTestId("job-card").first()).toContainText("fit");
});

test("approving a proposal submits it", async ({ page }) => {
  await onboard(page);
  await openDraft(page);
  await page.locator(".cite").first().focus();
  await expect(page.getByRole("tooltip").first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/02-studio.png` });
  await page.getByRole("button", { name: "Approve and send" }).click();
  await expect(page.getByTestId("final-status")).toContainText("submitted");
  await page.screenshot({ path: `${SHOTS}/03-submitted.png` });
  await page.getByRole("link", { name: "Agent run" }).click();
  await expect(page.getByText("Run finished")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/04-run.png`, fullPage: true });
});

test("rejecting needs a reason", async ({ page }) => {
  await onboard(page);
  await openDraft(page);
  await expect(page.getByRole("button", { name: "Reject" })).toBeDisabled();
  await page.getByLabel("Reason for rejecting").fill("Scope is unclear");
  await page.getByRole("button", { name: "Reject" }).click();
  await expect(page.getByTestId("final-status")).toContainText("rejected");
});

test("editing a draft re-checks compliance", async ({ page }) => {
  await onboard(page);
  await openDraft(page);
  await page.getByRole("button", { name: "Edit", exact: true }).click();
  const box = page.getByLabel("Cover letter");
  await box.fill(`${await box.inputValue()}\n\nMessage me on WhatsApp.`);
  await page.getByRole("button", { name: "Save edit" }).click();
  await expect(page.getByText("Compliance: Removed: off_platform")).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve and send" })).toBeVisible();
});

test("degraded mode shows a banner", async ({ page }) => {
  await onboard(page);
  await page.route("**/api/health", (route) => route.fulfill({
    json: { ok: true, marketplace: "unavailable", model_profile: "offline", llm: false, rag_variant: "v9" },
  }));
  await expect(page.getByTestId("degraded")).toContainText("Marketplace unavailable");
});

test("job detail, client reply and phone layout", async ({ page, request }) => {
  await onboard(page);
  await page.getByTestId("job-card").first().getByRole("link").first().click();
  await expect(page.getByText("Requirement to evidence")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/05-job.png`, fullPage: true });
  await page.getByRole("link", { name: "Inbox" }).click();
  const links = page.getByRole("link", { name: "Review draft" });
  await expect(links.first()).toBeVisible();
  const total = await links.count();
  for (let i = 0; i < total; i++) {
    await expect(links.first()).toBeVisible();
    await openDraft(page);
    await page.getByRole("button", { name: "Approve and send" }).click();
    await expect(page.getByTestId("final-status")).toBeVisible();
    await page.getByRole("link", { name: "Inbox" }).click();
    await page.waitForTimeout(500);
  }
  await request.post("http://localhost:8081/admin/tick?new_jobs=0", {
    headers: { Authorization: "Bearer dev-gigsim-token" },
  });
  await page.getByRole("link", { name: "Messages" }).click();
  await expect(page.getByLabel("Suggested reply").first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/06-messages.png` });
  await page.getByRole("button", { name: "Approve and send" }).first().click();
  await expect(page.getByText("Status: sent")).toBeVisible();
  await page.getByRole("link", { name: "Pipeline" }).click();
  await expect(page.getByRole("heading", { name: /submitted/ })).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/07-pipeline.png` });
  await page.getByRole("link", { name: "Analytics" }).click();
  await expect(page.getByText("jobs analysed")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/08-analytics.png`, fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("link", { name: "Inbox" }).click();
  await page.screenshot({ path: `${SHOTS}/09-phone.png` });
});
