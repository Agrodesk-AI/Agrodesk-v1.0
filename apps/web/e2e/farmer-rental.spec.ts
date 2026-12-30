import { expect, test } from "@playwright/test";
import messages from "../src/messages/en.json";
import hi from "../src/messages/hi.json";
import mr from "../src/messages/mr.json";
import type { Listing } from "../src/lib/rentals";

test.use({ channel: process.env.E2E_CHROMIUM_CHANNEL, serviceWorkers: "block" });

const listing: Listing = {
  id: "fixture-listing",
  owner_farmer_id: "fixture-owner",
  owner_name: "Fixture owner",
  tehsil_id: 1,
  tehsil_name: "Fixture tehsil",
  distance_rank: 0,
  kind: "tractor",
  title: "Verified fixture tractor",
  hp: 45,
  rate_paise: 70000,
  rate_unit: "hour",
  operator_included: false,
  fuel_included: false,
  notes: null,
  status: "active",
  verified: true,
  owner_rating: null,
  owner_rating_count: 0,
  owner_badges: [],
};

test("farmer edits rental terms and sees them before requesting equipment", async ({ page }, info) => {
  await page.setViewportSize({ width: 360, height: 800 });
  const principal = Buffer.from(JSON.stringify({
    kind: "farmer",
    exp: Math.floor(Date.now() / 1000) + 600,
  })).toString("base64url");
  // A synthetic client session is used with fixture responses for every backend request.
  await page.addInitScript((payload) => {
    localStorage.setItem("agrodesk.access", "fixture." + payload + ".fixture");
    localStorage.setItem("agrodesk.locale", "en");
  }, principal);
  let saved = listing;
  await page.route("**/api/backend/**", async (route) => {
    const pathname = new URL(route.request().url()).pathname;
    if (route.request().method() === "PATCH" && pathname.endsWith("/" + listing.id)) {
      const terms = route.request().postDataJSON();
      expect(terms).toEqual({
        rate_paise: 95000, rate_unit: "day", operator_included: true, fuel_included: false,
      });
      saved = { ...saved, ...terms };
      await route.fulfill({ json: saved });
      return;
    }
    const rows = pathname.endsWith("/v1/rentals/listings")
      ? [saved, { ...listing, id: "unverified-listing", title: "Other fixture tractor", verified: false }]
      : pathname.endsWith("/v1/rentals/listings/mine") ? [saved] : [];
    await route.fulfill({ json: rows });
  });

  await page.goto("/farm/rent");
  const listings = page.getByTestId("listing-list");
  await expect(listings.getByText("Other fixture tractor", { exact: true })).toBeVisible();
  for (const width of [360, 768, 1366]) {
    await page.setViewportSize({ width, height: 800 });
    const cards = await listings.locator("[data-card]").evaluateAll(nodes => nodes.map(node => node.getBoundingClientRect().top));
    expect(cards[0] === cards[1]).toBe(width >= 768);
    expect(await page.locator("html").evaluate(node => node.scrollWidth)).toBeLessThanOrEqual(width);
    if (process.env.DASHBOARD_SCREENSHOTS) await page.screenshot({ path: info.outputPath(width + ".png") });
  }
  const search = page.getByRole("searchbox", { name: messages.rent.searchEquipment });
  await search.fill("other tractor");
  await expect(listings.getByTestId("listing-request")).toHaveCount(1);
  await search.fill("absent model");
  await expect(page.getByText(messages.rent.noMatches)).toBeVisible();
  await search.fill("");
  await page.setViewportSize({ width: 360, height: 800 });
  await expect(listings.getByText(messages.rent.verified, { exact: true })).toHaveCount(1);
  await expect(listings.getByText("Verified fixture tractor", { exact: true }).locator(".."))
    .toContainText(messages.rent.verified);
  await listings.getByTestId("listing-request").first().click();
  await expect(page.locator("[data-sheet-panel]").getByText(messages.rent.disclaimer)).toBeVisible();

  await page.goto("/farm/rent/mine");
  await page.getByTestId("add-listing").click();
  await expect(page.getByText(messages.rent.disclaimer)).toBeVisible();
  await page.getByRole("button", { name: messages.rent.cancel }).click();

  await page.getByRole("button", { name: messages.rent.editListing }).click();
  await expect(page.getByTestId("listing-rate")).toHaveValue("700");
  await page.getByTestId("listing-rate").fill("950");
  await page.getByRole("button", { name: "/" + messages.rent.unit.day, exact: true }).click();
  await page.getByRole("checkbox", { name: messages.rent.withOperator }).check();
  await page.getByTestId("listing-save").click();
  await expect(page.getByText(/950/)).toBeVisible();

  await page.goto("/farm/rent");
  await listings.getByTestId("listing-request").first().click();
  const booking = page.locator("[data-sheet-panel]");
  await expect(booking.getByText(/950/)).toBeVisible();
  await expect(booking.getByText(messages.rent.withOperator)).toBeVisible();
  await expect(booking.getByText(messages.rent.withFuel)).toHaveCount(0);
  await expect(booking.locator('input[type="date"]').last()).toBeInViewport({ ratio: 1 });
});

for (const [locale, copy] of Object.entries({ en: messages, hi, mr })) {
  test(`${locale} farmer can retry cancellation of a posted rental need`, async ({ page }) => {
    const token = `test.${Buffer.from(JSON.stringify({
      kind: "farmer", exp: Math.floor(Date.now() / 1000) + 600,
    })).toString("base64url")}.test`;
    await page.setViewportSize({ width: 360, height: 800 });
    await page.addInitScript(({ value, locale }) => {
      localStorage.setItem("agrodesk.access", value);
      localStorage.setItem("agrodesk.locale", locale);
    }, { value: token, locale });
    const date = new Date().toISOString().slice(0, 10);
    const need = { id: "fixture-need", kind: "tractor", start_date: date, end_date: date };
    let attempts = 0;
    await page.route("**/api/backend/**", (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path.endsWith("/needs/mine")) {
        return route.fulfill({ json: [{ ...need, status: attempts === 2 ? "cancelled" : "open" }] });
      }
      if (path.endsWith(`/needs/${need.id}/cancel`)) {
        return ++attempts === 1 ? route.fulfill({ status: 503, json: {} }) : route.fulfill({ json: {} });
      }
      return route.fulfill({ json: [] });
    });
    await page.goto("/farm/rent");
    const cancel = page.getByRole("button", { name: copy.rent.cancelNeed });
    await cancel.click();
    await expect(page.getByText(copy.rent.cancelNeedFailed)).toBeVisible();
    await cancel.click();
    await expect(cancel).toHaveCount(0);
    await page.reload();
    await expect(page.getByTestId("empty-state")).toBeVisible();
    await expect(cancel).toHaveCount(0);
  });
}
