import { test, expect } from "@playwright/test";

// The desktop app signs in by itself from this computer (no login form).
test("opens the command centre without a login form", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page.locator("text=Boss command")).toBeVisible({ timeout: 20000 });
  await expect(page.locator('input[placeholder="Password"]')).toHaveCount(0);
  await expect(page.locator('button:has-text("Run full workflow")')).toBeVisible();
});

test("five main destinations are reachable", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page.locator("text=Boss command")).toBeVisible({ timeout: 20000 });
  for (const [href, heading] of [
    ["/workflows", "Workflows"],
    ["/agents", "AI Workforce"],
    ["/studio", "Content Studio"],
    ["/control", "Control Centre"],
  ] as const) {
    await page.goto(href);
    await expect(page.locator(`h1:has-text("${heading}")`)).toBeVisible({ timeout: 15000 });
  }
});

test("manager planning shows blocked", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page.locator("text=Boss command")).toBeVisible({ timeout: 20000 });
  await page.goto("/manager");
  await page.click('button:has-text("Plan instruction")');
  await expect(page.locator("text=BLOCKED").first()).toBeVisible({ timeout: 10000 });
});
