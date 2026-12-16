import { test, expect, Page } from "@playwright/test";
import path from "node:path";
import fs from "node:fs";

const SHOTS = path.resolve(process.cwd(), "../docs/screenshots");

type Target = { path: string; name: string; heading: string };

const PAGES: Target[] = [
  { path: "/dashboard", name: "overview", heading: "Boss command" },
  { path: "/workflows", name: "workflows", heading: "Workflows" },
  { path: "/agents", name: "ai-workforce", heading: "AI Workforce" },
  { path: "/studio", name: "content-studio", heading: "Content Studio" },
  { path: "/control", name: "control-centre", heading: "Control Centre" },
  { path: "/control/accounts", name: "social-accounts", heading: "Social Accounts" },
  { path: "/control/calendar", name: "publishing-calendar", heading: "Publishing calendar" },
  { path: "/control/governance", name: "governance", heading: "Governance" },
  { path: "/tasks", name: "tasks", heading: "Task board" },
  { path: "/approvals", name: "approvals", heading: "Approvals" },
  { path: "/publishing", name: "publishing", heading: "Publishing jobs" },
  { path: "/projects", name: "projects", heading: "Projects" },
  { path: "/settings", name: "settings", heading: "Settings" },
  { path: "/notifications", name: "notifications", heading: "Notifications" },
];

async function enter(page: Page) {
  await page.goto("/dashboard");
  await expect(page.locator("text=Boss command").first()).toBeVisible({ timeout: 30000 });
  await expect(page.locator("h1").first()).toBeVisible({ timeout: 30000 });
}

function watchErrors(page: Page) {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  return errors;
}

test.describe("visual review", () => {
  for (const target of PAGES) {
    test(`screenshot ${target.name}`, async ({ page }, info) => {
      const errors = watchErrors(page);
      await enter(page);
      await page.goto(target.path);
      await expect(page.locator(`text=${target.heading}`).first()).toBeVisible({ timeout: 30000 });
      await expect(page.locator("h1").first()).toBeVisible({ timeout: 30000 });
      // Let data load and animations settle.
      await page.waitForTimeout(1800);
      const dir = path.join(SHOTS, info.project.name);
      fs.mkdirSync(dir, { recursive: true });
      await page.screenshot({ path: path.join(dir, `${target.name}.png`), fullPage: true });
      expect(errors, `page errors on ${target.path}`).toEqual([]);
      // Every page must fit the viewport width (no horizontal overflow).
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow, `horizontal overflow on ${target.path}`).toBeLessThanOrEqual(1);
    });
  }
});

test("primary navigation works", async ({ page }) => {
  await enter(page);
  for (const [href, heading] of [
    ["/workflows", "Workflows"],
    ["/agents", "AI Workforce"],
    ["/studio", "Content Studio"],
    ["/control", "Control Centre"],
    ["/dashboard", "Boss command"],
  ] as const) {
    await page.goto(href);
    await expect(page.locator("h1").first()).toBeVisible({ timeout: 20000 });
    await expect(page.locator(`text=${heading}`).first()).toBeVisible({ timeout: 20000 });
  }
});

test("studio tabs switch without errors", async ({ page }) => {
  const errors = watchErrors(page);
  await enter(page);
  await page.goto("/studio");
  await expect(page.locator("h1", { hasText: "Content Studio" }).first()).toBeVisible({ timeout: 30000 });
  for (const label of ["Scripts", "Assets", "Edit and render", "Publish prep", "Overview"]) {
    await page.getByRole("tab", { name: new RegExp(`^${label}`) }).first().click();
    await page.waitForTimeout(600);
  }
  expect(errors).toEqual([]);
});

test("social accounts show requirements honestly", async ({ page }) => {
  await enter(page);
  await page.goto("/control/accounts");
  await expect(page.locator("h1", { hasText: "Social Accounts" }).first()).toBeVisible({ timeout: 30000 });
  await expect(page.locator("text=YouTube").first()).toBeVisible();
  await expect(page.locator("text=Instagram").first()).toBeVisible();
  await expect(page.locator("text=Redirect URI").first()).toBeVisible();
  await expect(page.locator('button:has-text("Connect")').first()).toBeVisible();
});

test("calendar month navigation works", async ({ page }) => {
  await enter(page);
  await page.goto("/control/calendar");
  const label = page.locator("div.min-w-\\[150px\\]").first();
  const before = await label.textContent();
  await page.getByRole("button", { name: "Next month" }).click();
  await expect(label).not.toHaveText(before || "");
  await page.getByRole("button", { name: "Today" }).click();
});

test("mobile sidebar opens and navigates", async ({ page }, info) => {
  test.skip(info.project.name !== "mobile", "mobile only");
  await enter(page);
  await page.getByRole("button", { name: /open navigation/i }).click();
  await page.getByRole("link", { name: /Control Centre/ }).first().click();
  await expect(page.locator("h1", { hasText: "Control Centre" }).first()).toBeVisible({ timeout: 20000 });
});
