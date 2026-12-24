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
  for (const screen of [
    { path: "/leads", api: "**/v1/leads", kind: "staff", empty: [] },
    { path: "/farm/community", api: "**/v1/community/feed?**", kind: "farmer", empty: { items: [], has_more: false } },
  ]) {
    test(`${locale} ${screen.path} distinguishes loading, failure, empty and offline`, async ({ page, context }) => {
      const token = `test.${Buffer.from(JSON.stringify({
        sub: "synthetic",
        dealer_id: screen.kind === "staff" ? "synthetic" : null,
        kind: screen.kind,
        role: screen.kind === "staff" ? "owner" : "farmer",
        exp: Math.floor(Date.now() / 1000) + 3600,
      })).toString("base64url")}.test`;
      await page.addInitScript(({ token, locale }) => {
        localStorage.setItem("agrodesk.access", token);
        localStorage.setItem("agrodesk.locale", locale);
      }, { token, locale });
      await page.route("**/v1/inbox/summary", (route) => route.fulfill({ json: { needs_human: 0 } }));
      let releaseFirstRequest = () => {};
      const firstRequest = new Promise<void>((resolve) => { releaseFirstRequest = resolve; });
      let respondEmpty = false;
      await page.route(screen.api, async (route) => {
        if (!respondEmpty) {
          await firstRequest;
          await route.fulfill({ status: 503, json: { detail: "test_unavailable" } });
        } else {
          await route.fulfill({ json: screen.empty });
        }
      });
      await page.goto(screen.path);
      await expect(page.getByTestId("loading-skeleton")).toBeVisible();
      releaseFirstRequest();
      await expect(page.getByTestId("screen-error")).toBeVisible();
      await expect(page.getByTestId("empty-state")).toHaveCount(0);
      respondEmpty = true;
      await page.getByRole("button", { name: copy.common.tryAgain }).click();
      await expect(page.getByTestId("empty-state")).toBeVisible();
      await context.setOffline(true);
      await expect(page.getByTestId("offline-indicator")).toContainText(copy.common.offline);
      await context.setOffline(false);
      await expect(page.getByTestId("offline-indicator")).toHaveCount(0);
    });
  }
}

// A delayed result from another tab must not modify the currently selected feed.
test("community keeps delayed pagination within its original category", async ({ page }) => {
  const token = `test.${Buffer.from(JSON.stringify({
    kind: "farmer", exp: Math.floor(Date.now() / 1000) + 600,
  })).toString("base64url")}.test`;
  await page.addInitScript((value) => {
    localStorage.setItem("agrodesk.access", value);
    localStorage.setItem("agrodesk.locale", "en");
  }, token);
  let release = () => {};
  const delayed = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/v1/community/feed?**", async (route) => {
    const query = new URL(route.request().url()).searchParams;
    const tab = query.get("tab");
    const number = Number(query.get("page"));
    if (tab === "all" && number === 2) await delayed;
    const body = `${tab} page ${number}`;
    await route.fulfill({ json: { page: number, has_more: number === 1, items: [{
      id: body, kind: "ask", body, author_name: "Fixture", tehsil_name: "Fixture tehsil",
      author_badges: [], tags: {}, status: "published", created_at: new Date().toISOString(),
    }] } });
  });

  await page.goto("/farm/community");
  const oldPage = page.waitForRequest("**/v1/community/feed?tab=all&page=2");
  await page.getByRole("button", { name: en.community.more }).click();
  await oldPage;
  await page.getByRole("button", { name: en.community.tab.ask, exact: true }).click();
  await expect(page.getByText("ask page 1")).toBeVisible();
  const oldResponse = page.waitForResponse("**/v1/community/feed?tab=all&page=2");
  release();
  await oldResponse;
  await page.getByRole("button", { name: en.community.more }).click();
  await expect(page.getByText("ask page 2")).toBeVisible();
  await expect(page.getByText("all page 2")).toHaveCount(0);
});

test("admin appeal tabs ignore a delayed response from the previous tab", async ({ page }) => {
  const token = `test.${Buffer.from(JSON.stringify({
    kind: "staff", role: "platform_admin", exp: Math.floor(Date.now() / 1000) + 600,
  })).toString("base64url")}.test`;
  await page.addInitScript((value) => {
    localStorage.setItem("agrodesk.access", value);
    localStorage.setItem("agrodesk.locale", "en");
  }, token);
  let release = () => {};
  const delayed = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/v1/admin/farmers/appeals**", async (route) => {
    const reviewed = new URL(route.request().url()).searchParams.has("status");
    if (!reviewed) await delayed;
    await route.fulfill({ json: [{
      id: "fixture-appeal", farmer_name: "Fixture farmer", farmer_status: "warned",
      reason: reviewed ? "Reviewed fixture appeal" : "Pending fixture appeal",
      decision: reviewed ? "uphold" : null,
    }] });
  });

  const pending = page.waitForRequest("**/v1/admin/farmers/appeals");
  await page.goto("/admin/appeals");
  await pending;
  await page.getByRole("button", { name: en.appeal.reviewed }).click();
  await expect(page.getByText("Reviewed fixture appeal")).toBeVisible();
  const oldResponse = page.waitForResponse("**/v1/admin/farmers/appeals");
  release();
  await (await oldResponse).finished();
  await page.evaluate(() => new Promise<void>((resolve) =>
    requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
  await expect(page.getByText("Reviewed fixture appeal")).toBeVisible();
  await expect(page.getByText("Pending fixture appeal")).toHaveCount(0);
});
