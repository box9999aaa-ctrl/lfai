import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.describe("Phase 0 End-to-End Scaffold", () => {
  test("renders health contract, toggles RU/KZ and light/dark themes, and passes axe-core AA", async ({
    page,
  }, testInfo) => {
    const screenshotDir = process.env.SCREENSHOT_DIR;
    const isMobile = testInfo.project.name.includes("mobile");

    await page.goto("/");

    // 1. Verify Inter font, initial Russian localization, and CaseCard schema version
    await expect(page.locator("html")).toHaveAttribute("lang", "ru");
    const fontFamily = await page.evaluate(() => getComputedStyle(document.body).fontFamily);
    expect(fontFamily).toContain("Inter");

    await expect(page.getByRole("heading", { level: 1 })).toContainText(
      "Состояние контура и контракта",
    );
    await expect(page.getByTestId("schema-version-value")).toContainText("v0.1.0");

    // 2. Trigger live check against FastAPI backend via /api/health and wait for settled state
    const refreshBtn = page.getByTestId("refresh-health-btn");
    await Promise.all([
      page.waitForResponse((res) => res.url().includes("/api/health") && res.status() === 200),
      refreshBtn.click(),
    ]);
    await expect(refreshBtn).toBeEnabled();
    await expect(refreshBtn).toContainText("Проверить подключение");
    await expect(page.getByTestId("dep-api")).toContainText("Доступен");

    if (process.env.REQUIRE_FULL_STACK_HEALTH === "1") {
      await expect(page.getByTestId("overall-status-badge")).toContainText("Готов к работе");
      await expect(page.getByTestId("dep-postgres")).toContainText("Доступен");
      await expect(page.getByTestId("dep-redis")).toContainText("Доступен");
      await expect(page.getByTestId("dep-s3")).toContainText("Доступен");
    }

    if (screenshotDir) {
      await page.screenshot({
        path: path.join(screenshotDir, `${isMobile ? "mobile" : "desktop"}-light-ru.png`),
        fullPage: true,
      });
    }

    // 3. Accessibility check in Light Theme (RU)
    const lightAxe = await new AxeBuilder({ page }).analyze();
    expect(lightAxe.violations).toEqual([]);

    // 4. Switch language to Kazakh (KZ) and verify Kazakh glyphs & copy
    await page.getByTestId("lang-kk").click();
    await expect(page.locator("html")).toHaveAttribute("lang", "kk");
    await expect(page.getByRole("heading", { level: 1 })).toContainText(
      "Контур мен келісімшарт күйі",
    );
    await expect(refreshBtn).toContainText("Қосылымды тексеру");

    // 5. Switch to Dark Theme, wait for CSS transition completion, verify colors & axe-core AA
    await page.getByTestId("theme-toggle").click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await expect(page.locator("body")).toHaveCSS("background-color", "rgb(11, 18, 32)");
    await expect(page.getByTestId("lang-kk")).toHaveCSS(
      "background-color",
      "rgb(241, 236, 224)",
    );

    if (screenshotDir) {
      await page.screenshot({
        path: path.join(screenshotDir, `${isMobile ? "mobile" : "desktop"}-dark-kk.png`),
        fullPage: true,
      });
    }

    const darkAxe = await new AxeBuilder({ page }).analyze();
    expect(darkAxe.violations).toEqual([]);

    // 6. Keyboard-only navigation check
    await page.keyboard.press("Tab");
    const focusedTag = await page.evaluate(() => document.activeElement?.tagName ?? "");
    expect(["BUTTON", "A", "INPUT"]).toContain(focusedTag);
  });
});
