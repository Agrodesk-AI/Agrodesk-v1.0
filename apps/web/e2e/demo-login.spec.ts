import { test, expect } from "@playwright/test";

test.use({ channel: process.env.E2E_CHROMIUM_CHANNEL, serviceWorkers: "block" });

for (const [role, phone, code, other] of [
  ["owner", "9999900001", process.env.E2E_OWNER_FIXED_CODE, process.env.E2E_FARMER_FIXED_CODE],
  ["farmer", "9999900002", process.env.E2E_FARMER_FIXED_CODE, process.env.E2E_OWNER_FIXED_CODE],
] as const) {
  test(`local demo login for ${role}`, async ({ page, baseURL }) => {
    test.skip(!code || !other || !baseURL || !["localhost", "127.0.0.1"].includes(new URL(baseURL).hostname));
    test.setTimeout(90000);
    await page.goto("/login");
    await page.getByTestId("login-phone").fill(phone);
    await page.getByTestId("login-send").click();
    const input = page.getByTestId("login-code");
    await input.fill(other!);
    const denied = page.waitForResponse(response => response.url().endsWith("/otp/verify"));
    await page.getByTestId("login-verify").click();
    expect((await denied).status()).toBe(401);
    await input.fill(code!);
    await page.getByTestId("login-verify").click();
    if (role === "owner") {
      await page.waitForURL("**/today");
      await page.goto("/dashboard");
      await expect(page.getByTestId("workshop-dues")).toBeVisible({ timeout: 30000 });
      await expect(page.locator("main h1")).toHaveText("Demo Agrodesk Tractors");
    } else {
      await page.waitForURL("**/farm");
      await expect(page.getByTestId("kisan-mitra-bar")).toBeVisible({ timeout: 30000 });
      await expect(page.locator("main h1")).toContainText("Demo Farmer");
    }
  });
}
