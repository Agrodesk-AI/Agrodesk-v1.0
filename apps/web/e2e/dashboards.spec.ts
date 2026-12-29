import { expect, test } from "@playwright/test";
import en from "../src/messages/en.json";
import hi from "../src/messages/hi.json";
import mr from "../src/messages/mr.json";

test.use({ channel: process.env.E2E_CHROMIUM_CHANNEL, serviceWorkers: "block" });

for (const [locale, copy] of Object.entries({ en, hi, mr })) {
  for (const role of ["farmer", "owner"]) {
    test(`${locale} ${role} dashboard`, async ({ page }, testInfo) => {
      const farmer = role === "farmer";
      const token = `fixture.${Buffer.from(JSON.stringify({
        kind: farmer ? "farmer" : "staff", role, dealer_id: "fixture", sub: "fixture",
        exp: Math.floor(Date.now() / 1000) + 600,
      })).toString("base64url")}.fixture`;
      await page.addInitScript(({ token, locale }) => {
        localStorage.setItem("agrodesk.access", token);
        localStorage.setItem("agrodesk.locale", locale);
      }, { token, locale });
      const location = { id: 1, name: "Sample district" };
      const responses: Record<string, unknown> = {
        "/v1/me": { name: "Test owner", role: "owner" },
        "/v1/support/summary": { open: 4, needs_human: 3, urgent: 1, unassigned: 2 },
        "/v1/inbox/summary": { needs_human: 2 },
        "/v1/farmer/me": { display_name: "Demo", language: locale, status: "active",
          tehsil: { id: 2, name: "Sample tehsil" }, district: location, state: { name: "Sample state" } },
        "/v1/farmer/interests": [],
        "/v1/service/jobs": [{ status: "ready" }],
        "/v1/stock/summary": { available: 8, reserved: 2, stock_value: "800000", aged_90: 3, sold_value_this_month: "650000" },
        "/v1/dues/summary": { outstanding: "420000", overdue: "17000", collected_this_month: "230000" },
        "/v1/dealer/analytics/funnel": { stages: [], total: 0, win_rate: null, avg_days_to_close: null },
        "/v1/dealer/analytics/sources": { sources: [], total: 0, top_source: null },
        "/v1/dealer/brief-settings": { enabled: false, time: "09:00" },
        "/v1/dealer/dashboard": {
          dealer_name: "Demo Motors", generated_at: "2026-12-28T05:00:00Z",
          totals: { open_leads: 28, hot_open: 4, new_today: 7, overdue: 1, won_mtd: 6, lost_mtd: 1 },
          guide: { response_rate_30d: null, pending: 0, received_30d: 0, rerouted_away_30d: 0, due_soon: 0 },
          attention: { handoffs: 2, aged_stock: 3, jobs_ready: 1, dues_overdue: 1, dues_overdue_amount: "17000", stock_opens_24h: 0 },
          guide_leads: [], overdue_leads: [{ lead_id: "sample", customer_name: "Sample lead", next_action_at: "2026-12-28T04:00:00Z" }], sources_mtd: [], staff: [],
          pipeline: [{ stage: "new", count: 18 }, { stage: "contacted", count: 10 }],
        },
      };
      await page.route("**/api/backend/**", route => {
        const path = new URL(route.request().url()).pathname.slice("/api/backend".length);
        return route.fulfill({ json: responses[path] ?? [] });
      });
      await page.setViewportSize({ width: 360, height: 800 });
      await page.goto(farmer ? "/farm" : "/dashboard");
      await expect(page.locator("main h1")).toBeVisible({ timeout: 20000 });
      if (farmer) {
        await expect(page.getByRole("link", { name: copy.farm.talk, exact: true })).toBeInViewport();
        await expect(page.getByTestId("kisan-mitra-bar")).toBeInViewport();
        for (const href of ["/farm/catalogue", "/browse?kind=tractor&l=" + locale, "/farm/rent", "/farm/community"]) {
          await expect(page.locator(`main a[href="${href}"] img`)).toBeVisible();
        }
        await expect(page.getByText(copy.farm.tileBuy)).toBeInViewport({ ratio: 1 });
      } else {
        const team = page.getByTestId("ai-team");
        await expect(team.getByRole("heading")).toHaveText(copy.dashboard.aiTeam.title);
        for (const [name, href] of [
          [copy.landing.riva.name, "/leads"], [copy.landing.neel.name, "#team-today"],
          [copy.landing.kabir.name, "/stock"], [copy.landing.naira.name, "/support"], [copy.landing.mira.name, "/dues"],
        ]) {
          await expect(team.getByRole("link", { name })).toHaveAttribute("href", href);
        }
        await expect(team.locator('a[href="/support"]')).toContainText(/[3३]/);
        const totals = page.getByTestId("workshop-dues");
        const money = new Intl.NumberFormat(locale + "-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
        for (const value of [650000, 230000, 420000]) await expect(totals).toContainText(money.format(value));
        await expect(page.getByTestId("attention").locator('a[href="#overdue"]')).toBeInViewport();
        await expect(page.getByTestId("attention").locator('a[href="/inbox"]')).toBeVisible();
        const profile = team.getByRole("button", { name: copy.dashboard.aiTeam.view.replace("{name}", copy.landing.mira.name) });
        await profile.click();
        const dialog = page.getByRole("dialog", { name: copy.landing.mira.name });
        await expect(dialog).toContainText(copy.dashboard.aiTeam.about.mira);
        await expect(dialog.getByRole("link")).toHaveAttribute("href", "/dues");
        await page.keyboard.press("Escape");
        await expect(profile).toBeFocused();
        await page.getByRole("button", { name: copy.nav.more, exact: true }).click();
        await expect(page.locator("#dealer-more").getByRole("link", { name: copy.nav.settings })).toBeVisible();
        await page.keyboard.press("Escape");
      }
      for (const width of [360, 768, 1366]) {
        await page.setViewportSize({ width, height: 800 });
        await page.emulateMedia({ colorScheme: width === 1366 ? "dark" : "light", reducedMotion: "reduce" });
        await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
        await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
        const gridItems = farmer
          ? page.locator('main a:has(img[src*="find.webp"]), main a:has(img[src*="rent.webp"])')
          : page.locator('[data-testid="tile-open"], [data-testid="tile-overdue"]');
        await expect(gridItems).toHaveCount(2);
        const [first, third] = await Promise.all([gridItems.first().boundingBox(), gridItems.last().boundingBox()]);
        expect(first && third && (width === 360 ? third.y > first.y : third.y === first.y)).toBeTruthy();
        if (process.env.DASHBOARD_SCREENSHOTS) {
          await page.evaluate(() => Promise.all(Array.from(document.images, img => {
            img.loading = "eager";
            return img.decode();
          })));
          await page.screenshot({ path: testInfo.outputPath(width + ".png") });
          if (!farmer) await page.getByTestId("ai-team").screenshot({ path: testInfo.outputPath("team-" + width + ".png") });
        }
      }
      if (farmer) {
        await page.locator('a[href="/farm/chat#talk"]').click();
        await expect(page.getByText(copy.farm.voiceHint).or(page.getByText(copy.farm.chatMicError))).toBeVisible();
      } else {
        await page.route("**/v1/support/summary", route => route.fulfill({ status: 503, json: {} }));
        await page.route("**/v1/stock/summary", route => route.fulfill({ status: 503, json: {} }));
        await page.reload();
        await expect(page.getByTestId("ai-team").locator('a[href="/support"]')).toContainText(copy.dashboard.unavailable);
        await expect(page.getByTestId("workshop-dues")).toContainText(copy.dashboard.unavailable);
      }
    });
  }
}
