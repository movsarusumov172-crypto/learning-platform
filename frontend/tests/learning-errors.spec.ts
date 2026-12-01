import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: "test-token" } }));
});

test("долгая проверка и ошибки сохраняют ответы", async ({ page }) => {
  const path = { id: "p", title: "Python", status: "active", stages: [{ id: "s", title: "Начало", lessons: [{ id: "l", title: "Переменные", status: "available" }] }] };
  const lesson = { contract_version: "1.0", id: "l", path_id: "p", title: "Переменные", status: "in_progress", blocks: [{ id: "b", type: "text_input", content: { prompt: "Имя переменной" } }] };
  await page.route("**/api/v1/learning-paths/p", (route) => route.fulfill({ json: path }));
  await page.route("**/api/v1/learning-paths/p/lessons/l/start", (route) => route.fulfill({ json: lesson }));
  let status = 409;
  let release!: () => void;
  const wait = new Promise<void>((resolve) => { release = resolve; });
  let first = true;
  await page.route("**/api/v1/lessons/l/submissions", async (route) => {
    if (first) { first = false; await wait; }
    await route.fulfill({ status, json: { error: { code: "test_error" } } });
  });
  await page.goto("/courses/p/lessons/l");
  const answer = page.getByLabel("Имя переменной");
  await answer.fill("score");
  await page.getByRole("button", { name: "Проверить ответы" }).click();
  await expect(page.getByRole("button", { name: /Проверяем/ })).toBeDisabled();
  await expect(answer).toBeDisabled();
  release();
  const alert = page.getByRole("main").getByRole("alert");
  await expect(alert).toContainText("Состояние урока изменилось");
  await expect(answer).toHaveValue("score");
  for (const [next, text] of [[422, "Не удалось принять ответы"], [429, "сейчас занят"], [503, "недоступен"]] as const) {
    status = next;
    await page.getByRole("button", { name: "Проверить ответы" }).click();
    await expect(alert).toContainText(text);
    await expect(answer).toHaveValue("score");
  }
});

test("недоступная тема предлагает готовое направление", async ({ page }) => {
  await page.route("**/api/v1/learning-paths", (route) => route.fulfill({ status: 503, json: { error: { code: "generation_unavailable" } } }));
  await page.goto("/onboarding?direction=custom&topic=История");
  await page.getByLabel("Начинаю с нуля").check();
  await page.getByRole("button", { name: "Продолжить" }).click();
  await page.getByLabel("Твоя цель").fill("Узнать историю");
  await page.getByRole("button", { name: "Сохранить пожелания" }).click();
  await page.getByRole("button", { name: "Сформировать курс" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Выбери готовое направление");
});
