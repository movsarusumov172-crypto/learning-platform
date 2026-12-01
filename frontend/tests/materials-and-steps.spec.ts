import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: "test-token" } }));
});

test("текстовый конспект открывается и редактируется локально", async ({ page }) => {
  await page.goto("/materials");
  await page.getByRole("button", { name: "Открыть файл" }).setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("Мой конспект") });
  await expect(page.getByLabel("Текст материала")).toHaveValue("Мой конспект");
  await expect(page.getByText("Открыт файл:")).toContainText("notes.txt");
  await page.getByLabel("Текст материала").fill("Дополненная заметка");
  await expect(page.getByText("Создание уроков из материалов", { exact: false })).toBeVisible();
});

test("задания можно проходить по одному без потери ответов", async ({ page }) => {
  await page.route("**/api/v1/learning-paths/p", (route) => route.fulfill({ json: { id: "p", title: "Курс", status: "active", stages: [{ id: "s", title: "Этап", lessons: [{ id: "l", title: "Урок", status: "available" }] }] } }));
  await page.route("**/api/v1/learning-paths/p/lessons/l/start", (route) => route.fulfill({ json: { contract_version: "1.0", id: "l", path_id: "p", title: "Урок", status: "in_progress", blocks: [{ id: "a", type: "text_input", content: { prompt: "Первый ответ" } }, { id: "b", type: "text_input", content: { prompt: "Второй ответ" } }] } }));
  await page.goto("/courses/p/lessons/l");
  await page.getByRole("button", { name: "По одному" }).click();
  await expect(page.getByText("Задание 1 из 2")).toBeVisible();
  await page.getByLabel("Первый ответ").fill("Первый");
  await page.getByRole("navigation", { name: "Навигация по заданиям" }).getByRole("button", { name: "Далее" }).click();
  await expect(page.getByLabel("Первый ответ")).toHaveCount(0);
  await page.getByLabel("Второй ответ").fill("Второй");
  await expect(page.getByRole("button", { name: "Проверить ответы" })).toBeEnabled();
  await page.getByRole("navigation", { name: "Навигация по заданиям" }).getByRole("button", { name: "Назад" }).click();
  await expect(page.getByLabel("Первый ответ")).toHaveValue("Первый");
});

test("свой материал прикрепляется явно и не отправляется без контракта", async ({ page }) => {
  let requests = 0;
  await page.route("**/api/v1/mentor/messages", (route) => { requests++; return route.abort(); });
  await page.goto("/materials");
  await page.getByRole("button", { name: "Спросить наставника по тексту" }).click();
  await expect(page.getByText("Сначала вставь текст или открой конспект.")).toBeVisible();
  await page.getByLabel("Текст материала").fill("Моя заметка о циклах");
  await page.getByRole("button", { name: "Спросить наставника по тексту" }).click();
  await expect(page.getByText("Материал: Текст из заметки")).toBeVisible();
  await page.getByLabel("Сообщение помощнику").fill("Объясни это");
  await expect(page.getByRole("button", { name: "Отправить сообщение" })).toBeDisabled();
  expect(requests).toBe(0);
  await page.getByRole("button", { name: "Убрать материал" }).click();
  await expect(page.getByRole("button", { name: "Отправить сообщение" })).toBeEnabled();
});

test("фото сжимается локально и ограничено 15 МБ", async ({ page }) => {
  await page.goto("/materials");
  const file = page.getByLabel("Выбрать фото материала");
  await file.setInputFiles("public/study-poster.jpg");
  await expect(page.getByAltText("Предпросмотр сжатого фото")).toBeVisible();
  await file.setInputFiles({ name: "large.jpg", mimeType: "image/jpeg", buffer: Buffer.alloc(15 * 1024 * 1024 + 1) });
  await expect(page.getByRole("region", { name: "Фото материала" }).getByRole("alert")).toContainText("15 МБ");
});
