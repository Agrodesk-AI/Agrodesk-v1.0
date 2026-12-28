import { test, expect, type Page } from "@playwright/test";
import en from "../src/messages/en.json";
import hi from "../src/messages/hi.json";
import mr from "../src/messages/mr.json";
test.use({
  channel: process.env.E2E_CHROMIUM_CHANNEL,
  serviceWorkers: "block",
});
test.setTimeout(80000);

function pair(kind: string) {
  const token = Buffer.from(
    JSON.stringify({
      kind,
      role: kind,
      sub: "sample",
      exp: Math.floor(Date.now() / 1000) + 3600,
    }),
  ).toString("base64url");
  return {
    access_token: "test." + token + ".test",
    refresh_token: "fixture",
    active_kind: kind,
    profiles: [],
  };
}

async function shot(page: Page, name: string) {
  const dir = process.env.ACCOUNT_PREVIEWS;
  if (!dir) return;
  await page.addStyleTag({ content: "nextjs-portal{display:none}" });
  await page.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all(Array.from(document.images, (i) => i.decode()));
    window.scrollTo(0, 0);
  });
  await page.screenshot({ path: dir + "/" + name + ".png", fullPage: true });
}

for (const [locale, m] of Object.entries({ en, hi, mr })) {
  for (const role of ["farmer", "dealer"]) {
    test(locale + " " + role + " registration", async ({ page }) => {
      const dealer = role === "dealer";
      const width = locale === "en" ? 1440 : 360;
      await page.setViewportSize({ width, height: width === 360 ? 800 : 960 });
      await page.emulateMedia({
        colorScheme: locale === "mr" ? "dark" : "light",
      });
      await page.addInitScript(
        (l) => localStorage.setItem("agrodesk.locale", l),
        locale,
      );
      const calls: string[] = [];
      await page.route("**/v1/**", async (route) => {
        const req = route.request(),
          path = new URL(req.url()).pathname.split("/v1/")[1];
        calls.push(path);
        if (path === "onboarding/status")
          return route.fulfill({
            status: 404,
            json: { detail: "no_onboarding_dealer" },
          });
        if (path === "auth/otp/verify" && req.postDataJSON().code === "111111")
          return route.fulfill({
            status: 401,
            json: { detail: "invalid_otp" },
          });
        if (path === "auth/otp/verify")
          return route.fulfill({ json: pair("account") });
        if (path === "farmer/onboard")
          return route.fulfill({ json: pair("farmer") });
        if (path.startsWith("locations/"))
          return route.fulfill({
            json: [{ id: 1, name: "Sample", name_en: "Sample" }],
          });
        if (path === "onboarding/start")
          expect(req.postDataJSON()).not.toHaveProperty("owner_phone");
        return route.fulfill({ json: {} });
      });
      const id = (s: string) => page.getByTestId(s);
      const capture = async (s: string) => {
        expect(
          await page.evaluate(() => document.documentElement.scrollWidth),
        ).toBeLessThanOrEqual(width);
        await shot(page, role + "-" + s + "-" + locale);
      };
      await page.goto("/login?role=" + role);
      await expect(page.locator("html")).toHaveAttribute("lang", locale);
      await expect(id("role-" + role)).toHaveAttribute("aria-pressed", "true");
      await capture("login");
      await page
        .getByRole("link", { name: m.access.signUp, exact: true })
        .click();
      await expect(id("role-" + role)).toHaveAttribute("aria-pressed", "true");
      await page.waitForURL("**/signup?role=" + role);
      await capture("signup");
      await id("login-phone").fill("9999911001");
      await id("login-send").click();
      await id("login-code").fill("111111");
      await id("login-verify").click();
      await expect(page.getByText(m.login.errors.badCode)).toBeVisible();
      await id("login-code").fill("424242");
      await id("login-verify").click();
      await id("confirm-role").click();
      const next = id(dealer ? "dealer-next" : "onb-submit");
      if (dealer) {
        await id("owner").fill("Demo Owner");
        await id("business").fill("Green Field Tractors");
        await id("brands").fill("Sample Motors");
        await capture("setup");
        await next.click();
        await expect(
          page.getByRole("heading", { name: m.access.hours }),
        ).toBeVisible();
        await capture("hours");
      } else {
        await id("onb-name").fill("Demo Farmer");
        await id("onb-dob").fill("2020-01-01");
        await next.click();
        await expect(
          page.getByText(m.onboarding.errors.age_gate),
        ).toBeVisible();
        await id("onb-dob").fill("1980-01-01");
        await id("onb-name").focus();
        await capture("setup");
      }
      await next.click();
      for (const field of ["state", "district", "tehsil"])
        await id("loc-" + field).selectOption("1");
      await next.click();
      if (dealer) {
        await expect(
          page.getByRole("heading", { name: m.access.review }),
        ).toBeVisible();
        await next.click();
        await expect(
          page.getByRole("heading", { name: m.access.waiting }),
        ).toBeVisible();
        await capture("pending");
        await page.locator("details summary").click();
        await page.locator("details input").first().fill("Sample Team");
        await page.locator("details input").last().fill("9999911003");
        await page.locator("details button[type=submit]").click();
        await expect(page.getByText(m.access.added)).toBeVisible();
        expect(calls.filter((p) => p === "onboarding/start")).toHaveLength(1);
      } else await page.waitForURL("**/farm");
    });
  }
}

test("an existing farmer can correct a dealer sign-in without opening a second profile", async ({
  page,
}) => {
  await page.route("**/v1/auth/otp/**", (route) =>
    route.fulfill({ json: pair("farmer") }),
  );
  await page.goto("/login?role=dealer");
  await page.getByTestId("login-phone").fill("9999911001");
  await page.getByTestId("login-send").click();
  await page.getByTestId("login-code").fill("424242");
  await page.getByTestId("login-verify").click();
  await expect(page.getByText(en.access.foundFarmer)).toBeVisible();
  await page.getByText(en.login.changeNumber).click();
  await expect(page.getByTestId("login-phone")).toHaveValue("");
  expect(
    await page.evaluate(() => localStorage.getItem("agrodesk.access")),
  ).toBeNull();
});
