import { expect, test } from "@playwright/test";

test.skip(
  process.env.RUN_BACKEND_E2E !== "1",
  "Requires a running Backend with the integrated catalog and a real AI provider.",
);

test("the live Backend grades catalog answers, unlocks lessons and restores progress", async ({
  page,
}) => {
  test.setTimeout(180_000);
  await page.goto("/");
  await page.getByRole("link", { name: /Программирование/ }).click();
  await page.getByRole("button", { name: "Python", exact: true }).click();
  await page.getByRole("button", { name: "Продолжить" }).click();
  await page.getByLabel("Начинаю с нуля").check();
  await page.getByRole("button", { name: "Продолжить" }).click();
  await page.getByLabel("Твоя цель").fill("Самостоятельно писать программы Python");
  await page.getByRole("button", { name: "Сохранить пожелания" }).click();
  const created = page.waitForResponse(
    (response) => response.url().endsWith("/api/v1/learning-paths") &&
      response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Сформировать курс" }).click();
  const response = await created;
  expect(response.status()).toBe(201);
  expect(response.request().postDataJSON()).toMatchObject({
    direction_id: "programming", specialization_id: "python", current_level: "beginner",
  });
  await page.getByRole("link", { name: "Открыть карту курса" }).click();
  await page.waitForURL(/\/courses\/[^/]+$/);
  const mapUrl = page.url();
  await expect(page.getByText("Пройдено 0 из 10 уроков")).toBeVisible();
  await expect(page.getByText("Закрыт", { exact: true })).toHaveCount(9);
  await page.getByRole("link", { name: "Продолжить курс" }).click();
  await expect(page.getByRole("heading", { name: "Первый запуск и print", level: 1 }))
    .toBeVisible();
  const fields = page.getByRole("main").getByRole("textbox");
  const check = page.getByRole("button", { name: "Проверить ответы", exact: true });
  await expect(check).toBeDisabled();
  await fields.nth(0).fill("print('Привет')");
  await fields.nth(1).fill("Нужно закрыть кавычку перед скобкой: иначе строка не завершена.");
  await fields.nth(2).fill("print('неверный результат')");
  await check.click();
  await expect(page.getByText("Верных ответов: 2 из 3.")).toBeVisible({ timeout: 100_000 });
  await fields.nth(2).fill("print('Учусь')\nprint('Python')");
  await check.click();
  await expect(page.getByText("Верных ответов: 3 из 3.")).toBeVisible({ timeout: 100_000 });
  await page.getByRole("link", { name: "Следующий урок", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Переменные и присваивание", level: 1 }))
    .toBeVisible();
  await fields.nth(0).fill("total = 10\nprint(total)");
  await fields.nth(1).fill("Для присваивания нужен =, а == сравнивает значения.");
  await fields.nth(2).fill("price = 40\nquantity = 3\nprint(price * quantity)");
  await check.click();
  await expect(page.getByText("Верных ответов: 3 из 3.")).toBeVisible({ timeout: 100_000 });
  await page.getByRole("link", { name: "К карте курса", exact: true }).click();
  await expect(page.getByText("Пройдено 2 из 10 уроков")).toBeVisible();
  await page.goto(mapUrl);
  await expect(page.getByText("Пройдено 2 из 10 уроков")).toBeVisible();
  await expect(page.getByText("Пройден", { exact: true })).toHaveCount(2);
  await expect(page.getByRole("link", { name: /Числа и вычисления Доступен/ })).toBeVisible();
});

test("настоящий backend подключает гостевого наставника до создания курса", async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto("/");
  await page.getByRole("button", { name: "Открыть помощника" }).click();
  const question = page.getByLabel("Сообщение помощнику");
  await question.fill("Как начать обучение?");
  const session = page.waitForResponse(
    (response) => response.url().endsWith("/api/v1/guest-session") &&
      response.request().method() === "POST",
  );
  const mentor = page.waitForResponse(
    (response) => response.url().endsWith("/api/v1/mentor/messages"),
  );
  await question.press("Enter");
  expect((await session).status()).toBe(200);
  expect((await mentor).status()).toBe(200);
  await expect(page.getByRole("region", { name: "Чат с помощником" }))
    .not.toContainText("временно недоступен");
});

test("настоящий backend выдаёт письменную диагностику выбранного уровня", async ({ request }) => {
  const created = await request.post("/api/v1/learning-paths", {
    data: {
      direction_id: "programming", specialization_id: "python",
      current_level: "intermediate", learning_goal: "Изучить Python",
    },
  });
  expect(created.status()).toBe(201);
  const path = await created.json();
  expect(path.stages).toHaveLength(5);
  const diagnostic = await request.post(`/api/v1/learning-paths/${path.id}/diagnostics`, {
    data: { level: "normal" },
  });
  expect(diagnostic.status()).toBe(200);
  const lesson = await diagnostic.json();
  expect(lesson.blocks).toHaveLength(7);
  for (const block of lesson.blocks) {
    expect(block.type).toBe("practice");
    expect(block.content.language).toBe("python");
  }
});
