import { test, expect } from "@playwright/test";

test("login and dashboard", async ({ page }) => {
  await page.goto("/login");
  await page.fill('input[placeholder="Email"]', "boss@creatoros.local");
  await page.fill('input[placeholder="Password"]', "ChangeMe123!");
  await page.click('button:has-text("Sign in")');
  await expect(page).toHaveURL(/dashboard/);
  await expect(page.locator("text=Boss Dashboard")).toBeVisible();
});

test("manager planning shows blocked", async ({ page }) => {
  await page.goto("/login");
  await page.fill('input[placeholder="Email"]', "boss@creatoros.local");
  await page.fill('input[placeholder="Password"]', "ChangeMe123!");
  await page.click('button:has-text("Sign in")');
  await page.waitForURL(/dashboard/);
  await page.goto("/manager");
  await page.click('button:has-text("Plan instruction")');
  await expect(page.locator("text=BLOCKED").first()).toBeVisible({ timeout: 10000 });
});
