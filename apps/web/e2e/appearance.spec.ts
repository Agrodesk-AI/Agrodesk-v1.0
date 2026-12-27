import { expect, test } from "@playwright/test";
import en from "../src/messages/en.json";
import hi from "../src/messages/hi.json";
import mr from "../src/messages/mr.json";

test.use({ channel: process.env.E2E_CHROMIUM_CHANNEL, serviceWorkers: "block" });

for (const [locale, copy, width] of [
  ["en", en, 360],
  ["hi", hi, 768],
  ["mr", mr, 1280],
] as const) {
  test(`${locale} appearance follows the device until a manual choice`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.emulateMedia({ colorScheme: "dark" });
    await page.addInitScript((lang) => localStorage.setItem("agrodesk.locale", lang), locale);
    await page.goto("/login");
    const root = page.locator("html");
    const controls = page.getByRole("group", { name: copy.appearance.label });
    const system = controls.getByRole("button", { name: copy.appearance.system });
    await expect(system).toHaveAttribute("aria-pressed", "true");
    await expect(root).toHaveClass(/\bdark\b/);
    await expect(root).toHaveAttribute("lang", locale);
    const phone = page.getByTestId("login-phone");
    await phone.fill("123");
    await page.emulateMedia({ colorScheme: "light" });
    await expect(root).toHaveClass(/\blight\b/);
    await controls.getByRole("button", { name: copy.appearance.dark }).click();
    await expect(root).toHaveClass(/\bdark\b/);
    await expect(phone).toHaveValue("123");
    await page.reload();
    await expect(root).toHaveClass(/\bdark\b/);
    await system.click();
    await expect(root).toHaveClass(/\blight\b/);
    await expect(controls.locator('[aria-pressed="true"]')).toHaveCount(1);
    expect(await root.evaluate((el) => el.scrollWidth)).toBeLessThanOrEqual(width);
  });
}
