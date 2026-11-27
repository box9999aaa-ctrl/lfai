import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Фаза 3: вход, кабинет клиента, очередь юриста, два барьера (подпись юриста, затем
// согласие клиента), изоляция организаций. Нужны пользователи, созданные через
// `python -m lfai_api.cli create-user` (в CI — шаг «Seed e2e users»).

const PASSWORD = process.env.E2E_PASSWORD ?? "e2e-Password-123!";
const USERS = {
  client: "client@example.kz",
  client2: "client2@example.kz",
  lawyer: "lawyer@example.kz",
  operator: "operator@example.kz",
} as const;

test.skip(process.env.E2E_USERS_SEEDED !== "1", "E2E_USERS_SEEDED=1: тестовые пользователи не созданы");

async function signIn(page: Page, who: keyof typeof USERS) {
  await page.goto("/login");
  await page.getByTestId("input-email").fill(USERS[who]);
  await page.getByTestId("input-password").fill(PASSWORD);
  await page.getByTestId("login-submit").click();
  await expect(page).toHaveURL(/\/cases$/);
  await expect(page.getByTestId("who")).toContainText(USERS[who]);
}

async function signOut(page: Page) {
  await page.getByTestId("logout").click();
  await expect(page).toHaveURL(/\/login$/);
}

async function expectNoAxeViolations(page: Page) {
  const result = await new AxeBuilder({ page }).analyze();
  expect(result.violations).toEqual([]);
}

async function openFirstCase(page: Page): Promise<string> {
  await page.getByTestId("case-link").first().click();
  await expect(page).toHaveURL(/\/cases\/[0-9a-f-]{36}$/);
  return page.url().split("/").pop()!;
}

async function createCase(page: Page, debtor: string): Promise<void> {
  await page.getByTestId("new-case-open").first().click();
  await page.getByTestId("input-debtorName").fill(debtor);
  await page.getByTestId("input-debtorBin").fill("111222333444");
  await page.getByTestId("input-contractNumber").fill("Д-17/2026");
  await page.getByTestId("new-case-submit").click();
  await expect(page.getByTestId("cases-list")).toContainText(debtor);
}

const ADVANCE_STEPS: Array<[string, string]> = [
  ["qualifying", "Первичная проверка"],
  ["extracting", "Извлечение данных"],
  ["calculating", "Расчёт"],
  ["drafting", "Подготовка документа"],
  ["critiquing", "Проверка документа"],
  ["awaiting_lawyer_signature", "Ждёт подписи юриста"],
];

test.describe("Кабинеты и барьеры", () => {
  test("вход: ошибки, защита маршрутов, выход", async ({ page }) => {
    await page.goto("/cases");
    await expect(page).toHaveURL(/\/login$/);
    await expectNoAxeViolations(page);

    await page.getByTestId("login-submit").click();
    await expect(page.getByTestId("login-error")).toContainText("Введите почту и пароль");

    await page.getByTestId("input-email").fill(USERS.client);
    await page.getByTestId("input-password").fill("неверный-пароль-123");
    await page.getByTestId("login-submit").click();
    await expect(page.getByTestId("login-error")).toContainText("Неверная почта или пароль");
    await expectNoAxeViolations(page);

    await signIn(page, "client");
    // Перезагрузка не выбрасывает из системы: токен обновляется по cookie.
    await page.reload();
    await expect(page.getByTestId("who")).toContainText(USERS.client);
    await signOut(page);
    await page.goto("/cases");
    await expect(page).toHaveURL(/\/login$/);
  });

  test("путь от создания дела до согласованного документа", async ({ page }, testInfo) => {
    const screenshotDir = process.env.SCREENSHOT_DIR;
    const isMobile = testInfo.project.name.includes("mobile");
    const shot = async (p: Page, name: string) => {
      if (!screenshotDir) return;
      await p.screenshot({
        path: path.join(screenshotDir, `phase3-${isMobile ? "mobile" : "desktop"}-${name}.png`),
        fullPage: true,
      });
    };
    const debtor = `ТОО Должник ${Date.now()}`;

    // --- клиент создаёт дело
    await signIn(page, "client");
    await expect(page.getByTestId("new-case-open").first()).toBeVisible();
    await expectNoAxeViolations(page);
    await page.getByTestId("new-case-open").first().click();
    await page.getByTestId("input-debtorName").fill("Т");
    await page.getByTestId("input-debtorBin").fill("123");
    await page.getByTestId("new-case-submit").click();
    await expect(page.getByTestId("error-debtorName")).toBeVisible();
    await expect(page.getByTestId("error-debtorBin")).toBeVisible();
    await expectNoAxeViolations(page);
    await page.getByTestId("input-debtorName").fill(debtor);
    await page.getByTestId("input-debtorBin").fill("111222333444");
    await page.getByTestId("input-contractNumber").fill("Д-17/2026");
    await page.getByTestId("new-case-submit").click();
    await expect(page.getByTestId("cases-list")).toContainText(debtor);
    await shot(page, "client-list");

    const caseId = await openFirstCase(page);
    await expect(page.getByTestId("case-title")).toHaveText(debtor);
    await expect(page.getByTestId("stage-accepted")).toHaveAttribute("data-state", "current");
    await expect(page.getByTestId("actions")).toContainText("ничего не требуется");
    await expect(page.getByTestId("calculation")).toContainText("ещё не выполнен");
    await expect(page.getByTestId("document")).toContainText("Документ появится после подготовки");
    await expectNoAxeViolations(page);
    await shot(page, "client-case-new");
    await signOut(page);

    // --- оператор ведёт дело до подписи (до ИИ-контура этапы переводит человек)
    await signIn(page, "operator");
    await expect(page.getByTestId("cases-list")).toContainText(debtor);
    await page.goto(`/cases/${caseId}`);
    for (const [target, label] of ADVANCE_STEPS) {
      await page.getByTestId(`action-advance-${target}`).click();
      await expect(page.getByTestId("case-status")).toHaveText(label);
    }
    // Оператор не подписывает и не обходит барьеры.
    await expect(page.getByTestId("action-approve_lawyer_signature")).toHaveCount(0);
    await expect(page.getByTestId("action-approve_client")).toHaveCount(0);
    await expect(page.getByTestId("action-advance-ready_to_send")).toHaveCount(0);
    await signOut(page);

    // --- юрист: очередь, проверка, подпись
    await signIn(page, "lawyer");
    await expect(page.getByTestId("cases-list")).toContainText(debtor);
    await expect(page.getByTestId("needs-you").first()).toBeVisible();
    await expectNoAxeViolations(page);
    await shot(page, "lawyer-queue");
    await page.goto(`/cases/${caseId}`);
    await expect(page.getByTestId("review")).toContainText("parties.debtor.name");
    await expect(page.getByTestId("document-open")).toBeVisible();
    // Возврат на доработку требует комментария.
    await page.getByTestId("action-request_revision").click();
    await expect(page.getByTestId("case-message")).toContainText("Укажите комментарий");
    await expectNoAxeViolations(page);
    await shot(page, "lawyer-case");
    await page.getByTestId("action-approve_lawyer_signature").click();
    await expect(page.getByTestId("case-status")).toHaveText("Ждёт согласования клиента");
    // Подписав, юрист больше не может ни подписать, ни согласовать за клиента.
    await expect(page.getByTestId("action-approve_lawyer_signature")).toHaveCount(0);
    await expect(page.getByTestId("action-approve_client")).toHaveCount(0);
    await signOut(page);

    // --- клиент согласует: кнопки «Подписать» у клиента нет
    await signIn(page, "client");
    await expect(page.getByTestId("unread-count")).toBeVisible();
    await expect(page.getByTestId("needs-you").first()).toBeVisible();
    await page.goto(`/cases/${caseId}`);
    await expect(page.getByTestId("stage-awaiting_your_approval")).toHaveAttribute(
      "data-state",
      "current",
    );
    await expect(page.getByRole("button", { name: "Подписать" })).toHaveCount(0);
    await expect(page.getByTestId("document-open")).toBeVisible();
    await expect(page.getByTestId("review")).toHaveCount(0);
    await expectNoAxeViolations(page);
    await shot(page, "client-case-approval");
    await page.getByTestId("action-approve_client").click();
    await expect(page.getByTestId("decisions")).toContainText("Согласовано клиентом");
    await expect(page.getByTestId("actions")).toContainText("ничего не требуется");

    // Уведомление: прочитать и убедиться, что счётчик ушёл.
    await page.getByTestId("nav-notifications").click();
    await expect(page.getByTestId("notification").first()).toContainText(
      "ждёт вашего согласования",
    );
    await expectNoAxeViolations(page);
    const unread = await page.getByTestId("mark-read").count();
    for (let i = 1; i <= unread; i++) {
      await page.getByTestId("mark-read").first().click();
      await expect(page.getByTestId("mark-read")).toHaveCount(unread - i);
    }
    await expect(page.getByTestId("unread-count")).toHaveCount(0);
    await signOut(page);

    // --- оператор только фиксирует, что человек отправил документ
    await signIn(page, "operator");
    await page.goto(`/cases/${caseId}`);
    await expect(page.getByTestId("case-status")).toHaveText("Готово к отправке");
    await page.getByTestId("action-send").click();
    await expect(page.getByTestId("case-status")).toHaveText("Отправлено");
    await signOut(page);

    await signIn(page, "client");
    await page.goto(`/cases/${caseId}`);
    await expect(page.getByTestId("stage-sent")).toHaveAttribute("data-state", "current");
    await signOut(page);
  });

  test("организации изолированы: чужое дело не открывается", async ({ page }) => {
    await signIn(page, "client");
    const debtor = `ТОО Изоляция ${Date.now()}`;
    await expect(page.getByTestId("new-case-open").first()).toBeVisible();
    await createCase(page, debtor);
    const caseId = await openFirstCase(page);
    await signOut(page);

    // У второй организации дел нет и не будет: пустое состояние с одним действием.
    await signIn(page, "client2");
    await expect(page.getByTestId("cases-empty")).toBeVisible();
    await expect(page.getByTestId("cases-empty")).not.toContainText(debtor);
    await expectNoAxeViolations(page);
    await page.goto(`/cases/${caseId}`);
    await expect(page.getByTestId("case-error")).toContainText("Дело не найдено");
    await expectNoAxeViolations(page);
  });

  test("казахский язык сохраняется между экранами", async ({ page }) => {
    await page.goto("/login");
    await page.getByTestId("lang-kk").click();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Кіру");
    await page.getByTestId("input-email").fill(USERS.lawyer);
    await page.getByTestId("input-password").fill(PASSWORD);
    await page.getByTestId("login-submit").click();
    await expect(page).toHaveURL(/\/cases$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Жұмыс кезегі");
    await expectNoAxeViolations(page);
  });
});
