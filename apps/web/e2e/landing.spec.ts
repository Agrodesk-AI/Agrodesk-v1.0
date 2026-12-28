import { expect, test } from "@playwright/test";
import en from "../src/messages/en.json";
import hi from "../src/messages/hi.json";
import mr from "../src/messages/mr.json";

test.use({ channel: process.env.E2E_CHROMIUM_CHANNEL, serviceWorkers: "block" });

for (const [locale, { landing: t }] of Object.entries({ en, hi, mr })) {
  test("mobile public journey in " + locale, async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 800 });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.addInitScript(lang => localStorage.setItem("agrodesk.locale", lang), locale);
    const requests: string[] = [];
    page.on("request", req => { if (req.url().includes("/v1/")) requests.push(req.url()); });
    await page.goto("/");
    await expect(page.locator("html")).toHaveAttribute("lang", locale);
    await expect(page.getByRole("link", { name: t.dashboard })).toHaveAttribute("href", "/login");
    await expect(page.locator(".hero-photo")).toHaveCSS("animation-name", "none");
    for (const [role, agent] of [["farmers", t.kisan], ["dealers", t.riva]] as const) {
      await page.locator(".hero-copy a[href='/" + role + "']").click();
      await page.locator(".hero-primary").click();
      const demo = page.locator("#demo");
      await demo.getByRole("button", { name: agent.left }).click();
      await expect(demo.getByText(agent.leftAnswer)).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
      await demo.getByRole("button", { name: t.replay }).click();
      await expect(demo.getByText(agent.right)).toBeVisible();
      await page.locator("header a[href='/']").click();
    }
    expect(requests).toEqual([]);
  });
}

test("language preference and a direct assistant preview", async ({ page }) => {
  await page.goto("/");
  await page.locator("header button[popovertarget]").click();
  await page.locator("#public-preferences button[lang=hi]").click();
  await expect(page.locator("html")).toHaveAttribute("lang", "hi");
  await page.keyboard.press("Escape");
  await page.locator("a[href='/dealers?agent=neel#demo']").click();
  await page.waitForURL("**/dealers?agent=neel#demo");
  await expect(page.locator("#demo h3")).toHaveText(hi.landing.neel.name);
  for (const name of ["kabir", "mira", "naira", "riva"] as const) {
    await page.getByRole("button", { name: hi.landing[name].name, exact: true }).click();
    await expect(page.locator("#demo h3")).toHaveText(hi.landing[name].name);
  }
});
