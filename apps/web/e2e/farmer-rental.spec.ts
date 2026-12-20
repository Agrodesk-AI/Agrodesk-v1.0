import { expect, test } from "@playwright/test";
import messages from "../src/messages/en.json";
import type { Listing } from "../src/lib/rentals";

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

test("farmer sees verified rentals and terms before requesting or listing equipment", async ({ page }) => {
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
  await page.route("**/api/backend/**", async (route) => {
    const pathname = new URL(route.request().url()).pathname;
    const rows = pathname.endsWith("/v1/rentals/listings")
      ? [listing, { ...listing, id: "unverified-listing", title: "Other fixture tractor", verified: false }]
      : [];
    await route.fulfill({ json: rows });
  });

  await page.goto("/farm/rent");
  const listings = page.getByTestId("listing-list");
  await expect(listings.getByText("Other fixture tractor", { exact: true })).toBeVisible();
  await expect(listings.getByText(messages.rent.verified, { exact: true })).toHaveCount(1);
  await expect(listings.getByText("Verified fixture tractor", { exact: true }).locator(".."))
    .toContainText(messages.rent.verified);
  await listings.getByTestId("listing-request").first().click();
  await expect(page.locator("[data-sheet-panel]").getByText(messages.rent.disclaimer)).toBeVisible();

  await page.goto("/farm/rent/mine");
  await page.getByTestId("add-listing").click();
  await expect(page.getByText(messages.rent.disclaimer)).toBeVisible();
});
