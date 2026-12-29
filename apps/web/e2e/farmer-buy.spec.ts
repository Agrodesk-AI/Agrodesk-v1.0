import { expect, test } from "@playwright/test";
import en from "../src/messages/en.json";
import hi from "../src/messages/hi.json";
import mr from "../src/messages/mr.json";

test.use({ channel: process.env.E2E_CHROMIUM_CHANNEL, serviceWorkers: "block" });

for (const [locale, copy] of Object.entries({ en, hi, mr })) {
  test(`buying request in ${locale}`, async ({ page }, info) => {
    const token = "fixture." + Buffer.from(JSON.stringify({
      kind: "farmer", exp: Math.floor(Date.now() / 1000) + 600,
    })).toString("base64url") + ".fixture";
    await page.addInitScript(({ token, locale }) => {
      localStorage.setItem("agrodesk.access", token);
      localStorage.setItem("agrodesk.locale", locale);
    }, { token, locale });
    const posts: unknown[] = [];
    const location = { id: 1, name: "Fixture district" };
    await page.route("**/api/backend/**", route => {
      const path = new URL(route.request().url()).pathname;
      if (path.endsWith("/farmer/me")) return route.fulfill({ json: {
        language: locale, display_name: "Fixture", state: location, district: location, tehsil: location,
      } });
      if (path.endsWith("/consent-text")) return route.fulfill({ json: {
        text: "Fixture permission text", language: locale, version: "fixture-v1",
      } });
      if (path.endsWith("/interests") && route.request().method() === "POST") {
        posts.push(route.request().postDataJSON());
        return route.fulfill({ json: { id: "new-fixture" } });
      }
      return route.fulfill({ json: path.endsWith("/interests") && locale !== "hi"
        ? [{ id: "existing", status: "waitlist", brand_hint: "Fixture tractor" }] : [] });
    });
    await page.goto("/farm/buy");
    const submit = page.getByTestId("buy-submit");
    await expect(submit).toBeDisabled();
    await expect(page.getByText(locale === "hi" ? copy.farm.noOpenRequests : "Fixture tractor")).toBeVisible();
    const formCard = page.locator("[data-card]").filter({ has: submit });
    const requests = page.getByRole("heading", { name: copy.farm.myRequests });
    for (const [width, height] of [[360, 800], [768, 1024], [1366, 900]]) {
      await page.setViewportSize({ width, height });
      const [form, list] = await Promise.all([formCard.boundingBox(), requests.boundingBox()]);
      expect(form && list && (width < 1024 ? list.y >= form.y + form.height : list.x >= form.x + form.width)).toBeTruthy();
      expect(await page.locator("html").evaluate(el => el.scrollWidth)).toBeLessThanOrEqual(width);
      if (process.env.DASHBOARD_SCREENSHOTS) await page.screenshot({ path: info.outputPath(width + ".png"), fullPage: true });
    }
    const submitWidths: Record<string, number> = { en: 360, hi: 768, mr: 1366 };
    await page.setViewportSize({ width: submitWidths[locale], height: 800 });
    await page.getByLabel(copy.buy.brand).fill("Sample");
    await page.getByRole("button", { name: /41-50/ }).click();
    const nextMonth = page.getByRole("button", { name: copy.buy.timeline["1_3_months"], exact: true });
    await nextMonth.focus();
    await page.keyboard.press("Space");
    await expect(nextMonth).toHaveAttribute("aria-pressed", "true");
    await page.getByLabel(copy.buy.notes).fill("Fixture notes\nSecond line");
    await expect(submit).toBeDisabled();
    await page.getByTestId("consent-agree").check();
    await submit.click();
    await expect(page).toHaveURL(/\/farm$/);
    expect(posts).toEqual([{ brand_hint: "Sample", hp_min: 41, hp_max: 50, timeline: "1_3_months",
      notes: "Fixture notes\nSecond line", consent_granted: true, consent_version: "fixture-v1", consent_language: locale }]);
  });
}
