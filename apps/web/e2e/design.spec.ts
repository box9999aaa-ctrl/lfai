import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Дизайн «частный банк» (AGENTS.md §9): фоновый слой с изречениями, шрифты, принцип в подвале.

const LATIN = [
  "Vigilantibus et non dormientibus iura subveniunt",
  "Pacta sunt servanda",
  "Suum cuique",
  "Audiatur et altera pars",
  "Ubi ius, ibi remedium",
  "Dura lex, sed lex",
  "Res iudicata pro veritate accipitur",
  "Ei incumbit probatio qui dicit, non qui negat",
];

test.describe("Дизайн: фоновый слой и типографика", () => {
  test("слой изречений — декор: скрыт от скринридеров, только над формой, с переводом", async ({
    page,
  }, testInfo) => {
    await page.goto("/calculator");

    const backdrop = page.getByTestId("latin-backdrop");
    await expect(backdrop).toHaveAttribute("aria-hidden", "true");
    await expect(backdrop).toHaveCSS("pointer-events", "none");

    // Фраза лежит в атрибуте и рисуется псевдоэлементом: в дереве доступности её нет.
    const phrase = page.getByTestId("latin-phrase");
    const latin = await phrase.getAttribute("data-text");
    expect(LATIN).toContain(latin);
    await expect(phrase).toHaveText("");

    // Только над формой: ни форма, ни результат не содержат слой.
    await expect(page.getByTestId("calc-form").getByTestId("latin-backdrop")).toHaveCount(0);
    expect(await page.getByTestId("hero").evaluate((el) => el.contains(document.querySelector("form")))).toBe(false);

    // Под героем — одна строка с латынью и переводом на язык интерфейса.
    const caption = page.getByTestId("latin-caption");
    await expect(caption).toHaveAttribute("aria-hidden", "true");
    await expect(caption).toContainText(latin ?? "");
    const ruText = (await caption.textContent()) ?? "";
    expect(ruText).toMatch(/[А-Яа-я]/);

    await page.getByTestId("lang-kk").click();
    const kkText = (await page.getByTestId("latin-caption").textContent()) ?? "";
    expect(kkText).toContain(latin ?? "");
    expect(kkText).not.toBe(ruText);

    // Размер и анимация: одна фраза, 16 с, только transform и opacity.
    await expect(phrase).toHaveCSS("animation-name", "maxim-cycle");
    await expect(phrase).toHaveCSS("animation-duration", "16s");
    await expect(phrase).toHaveCSS("font-style", "italic");

    const screenshotDir = process.env.SCREENSHOT_DIR;
    if (screenshotDir) {
      await page.screenshot({
        path: path.join(screenshotDir, `design-hero-${testInfo.project.name}.png`),
      });
    }
  });

  test("после окончания цикла фраза меняется (пауза 2 с)", async ({ page }) => {
    await page.clock.install();
    await page.goto("/calculator");
    const first = await page.getByTestId("latin-phrase").getAttribute("data-text");

    // Не ждём 16 с настоящей анимации: сообщаем компоненту об окончании цикла.
    await page.getByTestId("latin-phrase").dispatchEvent("animationend");
    await page.clock.runFor(2100);

    await expect
      .poll(async () => page.getByTestId("latin-phrase").getAttribute("data-text"))
      .not.toBe(first);
    expect(LATIN).toContain(await page.getByTestId("latin-phrase").getAttribute("data-text"));
  });

  test("prefers-reduced-motion: одна статичная фраза без движения", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/calculator");

    const phrase = page.getByTestId("latin-phrase");
    await expect(phrase).toHaveCSS("animation-name", "none");
    await expect(phrase).toHaveCSS("opacity", "1");
    await expect(phrase).toHaveCSS("transform", "none");
    await expect(page.getByTestId("latin-caption")).toHaveCSS("opacity", "1");

    const before = await phrase.getAttribute("data-text");
    await page.waitForTimeout(500);
    expect(await phrase.getAttribute("data-text")).toBe(before);
  });

  test("шрифты: заголовки и суммы с засечками, казахские глифы есть в обоих шрифтах", async ({
    page,
  }) => {
    await page.goto("/calculator");
    await page.getByTestId("lang-kk").click();

    await expect(page.getByRole("heading", { level: 1 })).toHaveCSS(
      "font-family",
      /Source Serif 4/,
    );
    // Интерфейс остаётся на Inter.
    await expect(page.getByTestId("calc-submit")).toHaveCSS("font-family", /Inter/);

    const glyphs = "әғқңөұүһіӘҒҚҢӨҰҮҺІ";
    const loaded = await page.evaluate(async (text) => {
      await document.fonts.load('700 36px "Source Serif 4 Variable"', text);
      await document.fonts.load('italic 300 16px "Source Serif 4 Variable"', text);
      await document.fonts.load('400 16px "Inter Variable"', text);
      return {
        serif: document.fonts.check('700 36px "Source Serif 4 Variable"', text),
        serifItalic: document.fonts.check('italic 300 16px "Source Serif 4 Variable"', text),
        inter: document.fonts.check('400 16px "Inter Variable"', text),
      };
    }, glyphs);
    expect(loaded).toEqual({ serif: true, serifItalic: true, inter: true });
  });

  test("принцип в подвале; кнопки «Подписать» и слов про инвестиции и гарантии нет", async ({
    page,
  }) => {
    await page.goto("/calculator");
    await expect(page.getByTestId("principle")).toHaveText("Защищайте то, что вам причитается");

    const text = (await page.locator("body").innerText()).toLowerCase();
    for (const banned of ["подписать", "инвестиц", "гарантир", "доходност", "вернём деньги"]) {
      expect(text, banned).not.toContain(banned);
    }
  });

  test("axe-core AA: светлая и тёмная темы, RU и KZ, с живым фоновым слоем", async ({ page }) => {
    await page.goto("/calculator");
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

    await page.getByTestId("lang-kk").click();
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

    await page.getByTestId("theme-toggle").click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await expect(page.locator("body")).toHaveCSS("background-color", "rgb(11, 18, 32)");
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);

    // Видимый фокус на тёмной полосе шапки светлый.
    await page.getByTestId("lang-ru").focus();
    await expect(page.getByTestId("lang-ru")).toHaveCSS("outline-color", "rgb(241, 236, 224)");
  });

  test("мелкого текста нет: ничего мельче 12 px", async ({ page }) => {
    await page.goto("/calculator");
    const tooSmall = await page.evaluate(() => {
      const result: string[] = [];
      for (const el of document.querySelectorAll<HTMLElement>("body *")) {
        if (!el.childNodes.length) continue;
        const hasText = Array.from(el.childNodes).some(
          (n) => n.nodeType === Node.TEXT_NODE && (n.textContent ?? "").trim() !== "",
        );
        if (!hasText) continue;
        const size = parseFloat(getComputedStyle(el).fontSize);
        if (size < 12) result.push(`${el.tagName}.${el.className}: ${size}px`);
      }
      return result;
    });
    expect(tooSmall).toEqual([]);
  });
});
