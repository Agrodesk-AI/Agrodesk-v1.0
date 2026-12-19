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
