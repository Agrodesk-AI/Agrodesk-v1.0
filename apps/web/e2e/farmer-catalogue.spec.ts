import { expect, test } from "@playwright/test";
import en from "../src/messages/en.json";
import hi from "../src/messages/hi.json";
import mr from "../src/messages/mr.json";

test.use({
  channel: process.env.E2E_CHROMIUM_CHANNEL,
  serviceWorkers: "block",
  viewport: { width: 360, height: 800 },
});

for (const [locale, copy] of Object.entries({ en, hi, mr })) {
  test(`${locale} farmer can find a tractor model and open dealer options`, async ({ page }) => {
    const token = `fixture.${Buffer.from(JSON.stringify({
      kind: "farmer", exp: Math.floor(Date.now() / 1000) + 600,
    })).toString("base64url")}.fixture`;
    await page.addInitScript(({ token, locale }) => {
      localStorage.setItem("agrodesk.access", token);
      localStorage.setItem("agrodesk.locale", locale);
    }, { token, locale });

    const location = { id: 1, name: "Fixture district" };
    await page.route("**/api/backend/**", (route) => {
      if (route.request().url().endsWith("/v1/farmer/me")) {
        return route.fulfill({ json: {
          display_name: "Fixture farmer", language: locale, status: "active",
          tehsil: location, district: location, state: location,
        } });
      }
      return route.fulfill({ json: [] });
    });
    let unavailable = true;
    await page.route("**/v1/farmer/catalogue", (route) => {
      if (unavailable) return route.fulfill({ status: 503, json: {} });
      return route.fulfill({ json: [
        { brand: "Mahindra", model: "575 DI", hp: 47, drive: "2WD" },
        { brand: "John Deere", model: "5050 D", hp: 50, drive: "4WD" },
        { brand: "Fixture", model: "Compact", hp: null, drive: null },
      ] });
    });

    await page.goto("/farm");
    await page.getByRole("link", { name: copy.farm.tileBuy }).click();
    await expect(page.getByRole("heading", { name: copy.catalogue.title })).toHaveCSS("font-size", "20px");
    await expect(page.getByTestId("screen-error")).toBeVisible();
    unavailable = false;
    await page.getByRole("button", { name: copy.common.tryAgain }).click();

    const search = page.getByRole("searchbox", { name: copy.catalogue.search });
    await expect(page.getByRole("heading", { name: "Mahindra 575 DI" })).toBeVisible();
    const cards = page.locator("main li [data-card]");
    for (const [width, columns] of [[360, 1], [768, 2], [1366, 3]]) {
      await page.setViewportSize({ width, height: 800 });
      await expect.poll(() => cards.evaluateAll(nodes => {
        const tops = nodes.map(node => node.getBoundingClientRect().top);
        return tops.filter(top => top === tops[0]).length;
      })).toBe(columns);
      expect(await page.locator("html").evaluate(node => node.scrollWidth)).toBeLessThanOrEqual(width);
      for (const name of [copy.catalogue.used, copy.catalogue.contact]) {
        const bounds = await page.getByRole("link", { name }).boundingBox();
        expect(bounds?.height).toBeGreaterThanOrEqual(48);
      }
    }
    await page.setViewportSize({ width: 360, height: 800 });
    await search.fill("5050 john");
    await expect(page.getByRole("heading", { name: "John Deere 5050 D" })).toBeVisible();
    await expect(page.getByText("4WD", { exact: true })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Mahindra 575 DI" })).toHaveCount(0);
    await search.fill("no such model");
    await expect(page.getByText(copy.catalogue.empty)).toBeVisible();
    await expect(page.getByRole("link", { name: copy.catalogue.used }))
      .toHaveAttribute("href", `/browse?kind=tractor&l=${locale}`);
    await expect(page.getByRole("link", { name: copy.catalogue.contact })).toHaveAttribute("href", "/farm/buy");
    expect(await page.locator("html").evaluate((node) => node.scrollWidth)).toBeLessThanOrEqual(360);
  });
}
