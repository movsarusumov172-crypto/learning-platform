import { expect, test } from "@playwright/test";

test.skip(
  process.env.RUN_BACKEND_E2E !== "1",
  "Requires the running Backend in reference Python mode.",
);

test("the live Backend serves the catalog, checks attempts, unlocks lessons and restores progress", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("link", { name: /Программирование/ }).click();
  await page.getByRole("button", { name: "Python", exact: true }).click();
  await page.getByRole("button", { name: "Продолжить" }).click();
  await page.getByLabel("Начинаю с нуля").check();
  await page.getByRole("button", { name: "Продолжить" }).click();
  await page.getByLabel("Твоя цель").fill("Научиться работать с переменными");
  await page.getByRole("button", { name: "Сохранить пожелания" }).click();
  const created = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/v1/learning-paths") &&
      response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Сформировать курс" }).click();
  const response = await created;
  expect(response.status()).toBe(201);
  expect(response.request().postDataJSON()).toMatchObject({
    direction_id: "programming",
    specialization_id: "python",
    custom_topic: null,
  });

  await page.getByRole("link", { name: "Открыть карту курса" }).click();
  await page.waitForURL(/\/courses\/[^/]+$/);
  const mapUrl = page.url();
  await expect(page.getByText("Пройдено 0 из 2 уроков")).toBeVisible();
  await expect(page.getByText("Закрыт", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Продолжить курс" }).click();
  await expect(
    page.getByRole("heading", { name: "Переменные", exact: true, level: 1 }),
  ).toBeVisible();
  const check = page.getByRole("button", { name: "Проверить ответы" });
  await expect(check).toBeDisabled();
  await page.getByLabel("2score", { exact: true }).check();
  await page.getByLabel(/Введите имя переменной/).fill("score");
  await page.getByLabel(/Одной строкой присвойте/).fill("points = 7");
  await check.click();
  await expect(page.getByText("Верных ответов: 2 из 3.")).toBeVisible();
  await expect(page.getByText(/С цифры начинать нельзя/)).toBeVisible();
  await page.getByLabel("my_score", { exact: true }).check();
  await check.click();
  await expect(page.getByText("Верных ответов: 3 из 3.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Создать аккаунт" })).toBeVisible();

  await page.getByRole("link", { name: "Следующий урок" }).click();
  await expect(
    page.getByRole("heading", { name: "Вывод на экран", level: 1 }),
  ).toBeVisible();
  await page.getByLabel(/Какое число будет выведено/).fill("5");
  await check.click();
  await page.getByRole("link", { name: "К карте курса" }).click();
  await expect(page.getByText("Пройдено 2 из 2 уроков")).toBeVisible();
  await page.goto(mapUrl);
  await expect(page.getByText("Курс завершён", { exact: true })).toBeVisible();
  await expect(page.getByText("Пройден", { exact: true })).toHaveCount(2);
});

test("настоящий backend создаёт гостевую сессию для наставника до курса", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Открыть помощника" }).click();
  const question = page.getByLabel("Сообщение помощнику");
  await question.fill("Как начать обучение?");
  const session = page.waitForResponse((response) => response.url().endsWith("/api/v1/guest-session") && response.request().method() === "POST");
  const mentor = page.waitForResponse((response) => response.url().endsWith("/api/v1/mentor/messages"));
  await question.press("Enter");
  expect((await session).status()).toBe(200);
  expect((await mentor).status()).toBe(503);
  await expect(page.getByRole("region", { name: "Чат с помощником" }).getByRole("alert")).toContainText("временно недоступен");
  await expect(question).toHaveValue("Как начать обучение?");
});

test("настоящий backend возвращает ошибки недоступной темы и диагностики", async ({ request }) => {
  const unsupported = await request.post("/api/v1/learning-paths", { data: { custom_topic: "Архитектура Рима", current_level: "beginner", learning_goal: "Изучить историю" } });
  expect(unsupported.status()).toBe(503);
  expect((await unsupported.json()).error.code).toBe("generation_unavailable");
  const created = await request.post("/api/v1/learning-paths", { data: { direction_id: "programming", specialization_id: "python", current_level: "intermediate", learning_goal: "Изучить Python" } });
  expect(created.status()).toBe(201);
  const path = await created.json();
  const diagnostic = await request.post(`/api/v1/learning-paths/${path.id}/diagnostics`, { data: { level: "normal" } });
  expect(diagnostic.status()).toBe(503);
});
