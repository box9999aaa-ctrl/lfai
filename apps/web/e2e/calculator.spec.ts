import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

/** ISO date `daysAgo` days before today. Day-level drift against Kazakhstan time is harmless. */
function isoDaysAgo(daysAgo: number): string {
  return new Date(Date.now() - daysAgo * 86_400_000).toISOString().slice(0, 10);
}

const NBSP = "[\\s\\u00a0]";
const money = (digits: string) =>
  new RegExp(`^${digits.replace(/ /g, NBSP)}${NBSP}₸$`);

async function fillForm(
  page: Page,
  values: Partial<Record<
    "debtAmount" | "dueDate" | "penaltyRate" | "penaltyCap" | "paidAmount" | "paidDate",
    string
  >>,
) {
  for (const [name, value] of Object.entries(values)) {
    await page.getByTestId(`input-${name}`).fill(value);
  }
}

test.describe("Public calculator", () => {
  test("validates, calculates against the real API, and passes axe-core AA", async ({
    page,
  }, testInfo) => {
    const screenshotDir = process.env.SCREENSHOT_DIR;
    const isMobile = testInfo.project.name.includes("mobile");
    const shot = async (name: string) => {
      if (!screenshotDir) return;
      await page.screenshot({
        path: path.join(screenshotDir, `calculator-${isMobile ? "mobile" : "desktop"}-${name}.png`),
        fullPage: true,
      });
    };

    await page.goto("/calculator");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("Калькулятор долга и пени");
    await expect(page.locator("html")).toHaveAttribute("lang", "ru");

    // 1. Empty submit: no request is sent, errors are shown, focus moves to the first bad field.
    let apiCalls = 0;
    page.on("request", (req) => {
      if (req.url().includes("/api/v1/public/calculate") && req.method() === "POST") apiCalls += 1;
    });
    await page.getByTestId("calc-submit").click();
    await expect(page.getByTestId("calc-error-summary")).toBeVisible();
    await expect(page.getByTestId("error-debtAmount")).toContainText("Заполните поле");
    await expect(page.getByTestId("error-dueDate")).toContainText("Заполните поле");
    await expect(page.getByTestId("input-debtAmount")).toBeFocused();
    await expect(page.getByTestId("input-debtAmount")).toHaveAttribute("aria-invalid", "true");
    expect(apiCalls).toBe(0);
    await shot("errors");

    const errorAxe = await new AxeBuilder({ page }).analyze();
    expect(errorAxe.violations).toEqual([]);

    // 2. A valid form. Due 400 days ago at 0.1 %/day passes a 10 % cap, whatever today is.
    await fillForm(page, {
      debtAmount: "1 000 000",
      dueDate: isoDaysAgo(400),
      penaltyRate: "0,1",
      penaltyCap: "10",
    });
    await expect(page.getByTestId("error-debtAmount")).toHaveCount(0);

    await page.getByTestId("calc-submit").click();
    await expect(page.getByTestId("calc-result")).toBeVisible();
    expect(apiCalls).toBe(1);

    // 1 000 000 debt + 100 000 capped penalty; duty 3 % of 1 100 000 for a legal entity.
    await expect(page.getByTestId("result-claim-total")).toHaveText(money("1 100 000"));
    await expect(page.getByTestId("result-principal")).toHaveText(money("1 000 000"));
    await expect(page.getByTestId("result-penalty")).toHaveText(money("100 000"));
    await expect(page.getByTestId("result-duty")).toContainText(/33[\s\u00a0]000/);
    await expect(page.getByTestId("result-duty")).toContainText(
      new RegExp(`3${NBSP}%${NBSP}от суммы требования`),
    );
    await expect(page.getByTestId("result-duty")).not.toContainText("% %");
    await expect(page.getByTestId("result-cap-note")).toBeVisible();
    await expect(page.getByTestId("result-limitation")).toHaveAttribute("data-status", "ok");
    await expect(page.getByTestId("calc-disclaimer")).toContainText("не юридическая консультация");
    await expect(page.getByRole("heading", { name: "Результат расчёта" })).toBeFocused();

    // 3. The working is one tap away.
    await page.getByTestId("how-calculated").click();
    await expect(page.getByRole("table")).toBeVisible();
    await expect(page.getByRole("columnheader", { name: "Пеня" })).toBeVisible();

    await shot("result-light-ru");
    const lightAxe = await new AxeBuilder({ page }).analyze();
    expect(lightAxe.violations).toEqual([]);

    // 4. Kazakh, then dark theme.
    await page.getByTestId("lang-kk").click();
    await expect(page.locator("html")).toHaveAttribute("lang", "kk");
    await expect(page.getByRole("heading", { level: 1 })).toContainText(
      "Берешек пен өсімпұл калькуляторы",
    );
    await expect(page.getByRole("heading", { name: "Есеп нәтижесі" })).toBeVisible();

    await page.getByTestId("theme-toggle").click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    // Wait for the colour transition to finish so the screenshot and the contrast check are stable.
    await expect(page.locator("body")).toHaveCSS("background-color", "rgb(17, 17, 16)");
    await shot("result-dark-kk");
    const darkAxe = await new AxeBuilder({ page }).analyze();
    expect(darkAxe.violations).toEqual([]);

    // 5. Reset clears both the form and the result.
    await page.getByTestId("calc-reset").click();
    await expect(page.getByTestId("calc-result")).toHaveCount(0);
    await expect(page.getByTestId("input-debtAmount")).toHaveValue("");
  });

  test("a partial payment is deducted and needs its date", async ({ page }) => {
    await page.goto("/calculator");
    await fillForm(page, {
      debtAmount: "1000000",
      dueDate: isoDaysAgo(60),
      paidAmount: "400000",
    });
    await page.getByTestId("calc-submit").click();
    await expect(page.getByTestId("error-paidDate")).toContainText("Укажите дату оплаты");
    await expect(page.getByTestId("input-paidDate")).toBeFocused();

    await fillForm(page, { paidDate: isoDaysAgo(30) });
    await page.getByTestId("calc-submit").click();
    await expect(page.getByTestId("calc-result")).toBeVisible();
    await expect(page.getByTestId("result-principal")).toHaveText(money("600 000"));
    await expect(page.getByTestId("result-paid")).toHaveText(money("400 000"));
    // No penalty terms were given: the form says so instead of showing a zero.
    await expect(page.getByTestId("result-penalty")).toHaveText("—");
    await expect(page.getByText("Пеня не рассчитывалась: ставка не указана")).toBeVisible();
  });

  test("an expired limitation period is flagged", async ({ page }) => {
    await page.goto("/calculator");
    await fillForm(page, { debtAmount: "500000", dueDate: isoDaysAgo(365 * 4) });
    await page.getByTestId("calc-submit").click();
    await expect(page.getByTestId("result-limitation")).toHaveAttribute("data-status", "expired");
    await expect(page.getByTestId("result-limitation")).toContainText("Срок истёк");
    await expect(page.getByTestId("result-warnings")).toContainText("срок исковой давности истёк");
  });

  test("shows a clear message when the service is rate limited or down", async ({ page }) => {
    const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*" };
    let status = 429;
    await page.route("**/api/v1/public/calculate", (route) =>
      status === 429
        ? route.fulfill({
            status: 429,
            headers: { ...cors, "Access-Control-Expose-Headers": "Retry-After", "Retry-After": "42" },
            contentType: "application/json",
            body: JSON.stringify({ detail: "rate limited" }),
          })
        : route.fulfill({ status: 503, headers: cors, body: "unavailable" }),
    );

    await page.goto("/calculator");
    await fillForm(page, { debtAmount: "100000", dueDate: isoDaysAgo(30) });

    await page.getByTestId("calc-submit").click();
    await expect(page.getByTestId("calc-failure")).toContainText(
      "Слишком много запросов. Повторите через 42 с.",
    );
    await expect(page.getByTestId("calc-result")).toHaveCount(0);
    await expect(page.getByTestId("calc-submit")).toBeEnabled();

    status = 503;
    await page.getByTestId("calc-submit").click();
    await expect(page.getByTestId("calc-failure")).toContainText("Сервер временно недоступен");
  });
});
