import { expect, test } from "@playwright/test";

// Smoke: page loads, demo image can be created, analyze button enables.
// Box-snapping assertions require the backend on :8000 (mock mode is enough).
test("grounding inspector loads and demo flow enables analyze", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Multimodal Grounding Inspector/i })).toBeVisible();
  await page.getByRole("button", { name: /Load demo image/i }).click();
  await expect(page.getByRole("button", { name: /Analyze/i })).toBeEnabled();
});

test("mock analyze streams text and at least one grounded box", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Load demo image/i }).click();
  await page.getByRole("button", { name: /Analyze/i }).click();
  await expect(page.getByText(/Cracked Support Beam/i).first()).toBeVisible({ timeout: 15000 });
  await expect(page.getByText(/Total processing/i)).toBeVisible();
});
