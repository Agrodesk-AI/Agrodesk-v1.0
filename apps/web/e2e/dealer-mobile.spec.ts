import { expect, test } from "@playwright/test";

test.use({ channel: process.env.E2E_CHROMIUM_CHANNEL, viewport: { width: 360, height: 800 }, serviceWorkers: "block" });

const date = "2026-12-18T12:00:00Z";
const customer = { id: "fixture", name: "Test Customer", phone: "+919000000099", language: "en" };
const lead = {
  id: "fixture", customer_id: "fixture", stage: "new", source: "kisan_mitra", score: "hot",
  model_interest: "Test tractor, 45 HP", next_action_at: date,
};
const stock = {
  id: "fixture", kind: "tractor", brand: "Test", model: "45 HP", status: "available",
  asking_price: "400000", hp: 45, photos: [], days_in_stock: 1, condition: "good",
};
const job = {
  id: "fixture", job_no: "10001", job_type: "repair", status: "open", created_at: date,
  customer_name: customer.name, customer_phone: customer.phone,
  tractor_model: "Test tractor, 45 HP", estimate_amount: "1000", lines: [],
};
const due = {
  id: "fixture", customer_name: customer.name, customer_phone: customer.phone,
  status: "open", kind: "service_bill", bucket: "not_due", amount: "1000", balance: "1000",
  days_overdue: 0, payments: [], due_on: "2027-01-18",
};
const dashboard = {
  dealer_name: "Test Dealer", generated_at: date,
  totals: { open_leads: 1, hot_open: 1, new_today: 1, overdue: 0, won_mtd: 0, lost_mtd: 0 },
  guide: { response_rate_30d: null, pending: 0, received_30d: 0, rerouted_away_30d: 0, due_soon: 0 },
  guide_leads: [], overdue_leads: [], pipeline: [], sources_mtd: [], staff: [],
};
const fixtures: Record<string, unknown> = {
  "/v1/dealer/dashboard": dashboard,
  "/v1/tasks/today": [],
  "/v1/leads": [lead],
  "/v1/leads/fixture": lead,
  "/v1/leads/fixture/events": [],
  "/v1/customers/fixture": customer,
  "/v1/customers/fixture/activity": [],
  "/v1/service/jobs": [job],
  "/v1/service/jobs/fixture": job,
  "/v1/service/jobs/fixture/card": { dealer_name: "Test Dealer", job },
  "/v1/stock": [stock],
  "/v1/stock/fixture": stock,
  "/v1/stock/fixture/price-history": [],
  "/v1/stock/summary": { available: 1, reserved: 0, sold_this_month: 0,
    sold_value_this_month: "0", stock_value: "400000", aged_90: 0,
    ageing: { fresh: 1, mid: 0, old: 0, critical: 0 } },
  "/v1/dues": [due],
  "/v1/dues/fixture": due,
  "/v1/dues/summary": {
    open_count: 1, outstanding: "1000", overdue: "0", collected_this_month: "0",
    promised_this_week: "0", buckets: [{ bucket: "not_due", count: 1, balance: "1000" }],
  },
  "/v1/parts": { items: [], low_stock_count: 0 },
  "/v1/inbox/summary": { needs_human: 0 },
  "/v1/inbox": [],
  "/v1/inbox/fixture": { customer_name: customer.name, phone: customer.phone, lead_id: "fixture", items: [], window_open: true, window_closes_at: date },
  "/v1/me": { name: "Test Owner", phone: customer.phone, role: "owner" },
  "/v1/users": [],
};

const screens = [
  "/dashboard", "/today", "/leads", "/leads/new", "/leads/import", "/leads/fixture",
  "/customers/fixture", "/inbox", "/inbox/fixture", "/service", "/service/fixture",
  "/service/fixture/card", "/stock", "/stock/fixture", "/parts", "/dues",
  "/dues/fixture", "/settings", "/profile",
];

for (const locale of ["en", "hi", "mr"]) {
test(`${locale}: all dealer routes fit 360 px and expose 48 px touch targets`, async ({ page }) => {
  test.setTimeout(180_000);
  const token = `test.${Buffer.from(JSON.stringify({
    sub: "synthetic", kind: "staff", role: "owner", dealer_id: "synthetic",
    exp: Math.floor(Date.now() / 1000) + 3600,
  })).toString("base64url")}.test`;
  await page.addInitScript(({ token, locale }) => {
    localStorage.setItem("agrodesk.access", token);
    localStorage.setItem("agrodesk.locale", locale);
  }, { token, locale });
  await page.route("**/api/backend/**", (route) => {
    const apiPath = new URL(route.request().url()).pathname.replace(/^\/api\/backend/, "");
    return apiPath in fixtures
      ? route.fulfill({ json: fixtures[apiPath] })
      : route.fulfill({ status: 404, json: { detail: "not_in_test_fixture" } });
  });

  for (const screen of screens) {
    await test.step(screen, async () => {
      await page.goto(screen);
      await expect(page.locator("main")).toBeVisible();
      await expect(page.getByTestId("loading-skeleton")).toHaveCount(0);
      await expect(page.getByTestId("screen-error")).toHaveCount(0);
      const mobile = await page.evaluate(() => {
        const selectors = "main button, main a[href], main input:not([type=hidden]), main select, main textarea, main summary, nav button, nav a[href]";
        const small = [...document.querySelectorAll<HTMLElement>(selectors)].flatMap((element) => {
          const control = element.matches("input[type=checkbox], input[type=radio]")
            ? (element.closest("label") ?? element) : element;
          const bounds = control.getBoundingClientRect();
          if (!bounds.width || !bounds.height || getComputedStyle(control).visibility !== "visible") return [];
          return bounds.width < 47.5 || bounds.height < 47.5
            ? [`${element.getAttribute("aria-label") ?? element.textContent?.trim() ?? element.tagName}: ${bounds.width}×${bounds.height}`] : [];
        });
        return { small, overflow: document.documentElement.scrollWidth - innerWidth };
      });
      expect(mobile.overflow, `${screen} has horizontal page overflow`).toBeLessThanOrEqual(0);
      expect(mobile.small, `${screen} has undersized controls`).toEqual([]);
    });
  }
});
}
