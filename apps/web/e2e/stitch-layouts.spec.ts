import { expect, test } from "@playwright/test";

test.use({ channel: process.env.E2E_CHROMIUM_CHANNEL, serviceWorkers: "block" });

for (const [role, routes] of [
  ["public", ["/", "/farmers", "/dealers", "/login", "/browse"]],
  ["farmer", ["/farm/community", "/farm/rent", "/farm/chat", "/farm/catalogue"]],
  ["platform_admin", ["/admin/dealers", "/admin/moderation", "/admin/disputes", "/admin/trust"]],
] as const) {
  test(role + " layouts reflow across the Stitch breakpoints", async ({ page }) => {
    test.setTimeout(120_000);
    const token = "fixture." + Buffer.from(JSON.stringify({
      role, kind: role === "farmer" ? "farmer" : "staff", exp: Date.now() / 1000 + 600,
    })).toString("base64url") + ".fixture";
    await page.addInitScript(({ token, role }) => {
      if (role !== "public") localStorage.setItem("agrodesk.access", token);
    }, { token, role });
    await page.route("**/api/backend/**", route => {
      const path = new URL(route.request().url()).pathname;
      let json: unknown = [];
      if (path.endsWith("/public/stock/browse")) json = { items: [], total: 0 };
      if (path.endsWith("/community/feed")) json = { items: [], has_more: false };
      if (path.endsWith("/admin/dealers")) json = ["A", "B"].map(id => ({
        id, name: "Fixture dealer " + id, brands: [], service_tehsils: [], routed_30d: 0,
        status: "active", created_at: "2026-12-01T12:00:00Z",
      }));
      return route.fulfill({ json });
    });
    for (const route of routes) {
      await page.goto(route);
      await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
      for (const [width, height] of [[360, 800], [800, 360], [768, 1024], [1440, 900]]) {
        await page.setViewportSize({ width, height });
        await page.emulateMedia({ reducedMotion: "reduce", colorScheme: width === 768 ? "light" : "dark" });
        await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
        if (route === "/admin/dealers") {
          const cards = page.getByTestId("dealer-list").locator("[data-card]");
          const [first, second] = await Promise.all([cards.nth(0).boundingBox(), cards.nth(1).boundingBox()]);
          expect(first && second && (width >= 768 ? first.y === second.y : first.y < second.y)).toBeTruthy();
        }
      }
    }
  });
}
