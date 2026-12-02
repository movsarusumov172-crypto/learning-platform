import { expect, test } from "@playwright/test";

const prompt = "Исправь код, чтобы вывести Привет.";
const broken = "print('Привет)";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({
    json: { csrf_token: "test-token" },
  }));
  await page.route("**/api/v1/learning-paths/p", (route) => route.fulfill({
    json: {
      id: "p", title: "Python", status: "active",
      stages: [{ id: "s", title: "Основы", lessons: [
        { id: "l", title: "Первый запуск", status: "in_progress" },
      ] }],
    },
  }));
  await page.route("**/api/v1/learning-paths/p/lessons/l/start", (route) => route.fulfill({
    json: {
      contract_version: "1.0", id: "l", path_id: "p", title: "Первый запуск",
      status: "in_progress", blocks: [
        { id: "repair", type: "practice", content: { prompt, language: "python" } },
        { id: "explain", type: "text_input", content: { prompt: "Почему возникла ошибка?" } },
      ],
    },
  }));
  let saved: { text: string } | null = null;
  let result: { block_id: string; is_correct: boolean; feedback: string; hint: null } | null = null;
  await page.route("**/blocks/repair/workspace", (route) => route.fulfill({
    json: { widget: { kind: "python", starter_code: broken, stdin: "" }, answer: saved, result },
  }));
  await page.route("**/blocks/repair/submissions", (route) => {
    const body = route.request().postDataJSON();
    saved = body.value;
    result = {
      block_id: "repair", is_correct: saved?.text === "print('Привет')",
      feedback: "Оценено сервером", hint: null,
    };
    return route.fulfill({ json: result });
  });
  await page.goto("/courses/p/lessons/l");
  await expect(page.getByRole("textbox", { name: prompt, exact: true })).toHaveText(broken);
});

test("редактор исполняет настоящий Python и показывает синтаксическую ошибку", async ({ page }) => {
  await expect(page.locator(".cm-lineNumbers")).toBeVisible();
  await page.getByRole("button", { name: "Запустить", exact: true }).click();
  const terminal = page.getByLabel("Терминал Python");
  await expect(terminal).toContainText("SyntaxError", { timeout: 45_000 });
  await page.getByRole("textbox", { name: prompt, exact: true }).fill("print('Привет')");
  await page.getByRole("button", { name: "Запустить", exact: true }).click();
  await expect(terminal).toContainText("Программа завершена", { timeout: 45_000 });
  await expect(terminal.locator("pre")).toHaveText("Привет\n");
  await expect(page.getByText("Задание зачтено", { exact: true })).toHaveCount(0);
});

test("проверка задания, исправление, переход и сохранение работают отдельно от запуска", async ({
  page,
}) => {
  const editor = page.getByRole("textbox", { name: prompt, exact: true });
  await page.getByRole("button", { name: "По одному", exact: true }).click();
  await editor.fill("print('Неверный результат')");
  await page.getByRole("button", { name: "Проверить задание", exact: true }).click();
  await expect(page.getByText("Пока неверно. Исправь код и проверь снова.")).toBeVisible();
  await expect(page.getByText("Задание 1 из 2")).toBeVisible();
  await editor.fill("print('Привет')");
  await page.getByRole("button", { name: "Проверить задание", exact: true }).click();
  await expect(page.getByText("Задание 2 из 2")).toBeVisible();
  await page.reload();
  await expect(editor).toHaveText("print('Привет')");
  await expect(page.getByText("Задание зачтено", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Вернуть исходный код" }).click();
  await expect(editor).toHaveText(broken);
  await expect(page.getByText("Задание зачтено", { exact: true })).toHaveCount(0);
});

test("input получает данные, а бесконечный цикл останавливается по лимиту", async ({ page }) => {
  const editor = page.getByRole("textbox", { name: prompt, exact: true });
  const terminal = page.getByLabel("Терминал Python");
  await editor.fill("first = int(input())\nsecond = int(input())\nprint(first + second)");
  await page.getByText("Входные данные для input()", { exact: true }).click();
  await page.getByLabel("По одному значению на строку").fill("8\n5");
  await page.getByRole("button", { name: "Запустить", exact: true }).click();
  await expect(terminal).toContainText("Программа завершена", { timeout: 45_000 });
  await expect(terminal.locator("pre")).toHaveText("13\n");
  await editor.fill("while True:\n    pass");
  await page.getByRole("button", { name: "Запустить", exact: true }).click();
  await expect(terminal).toContainText("превышен лимит 5 секунд", { timeout: 45_000 });
  await expect(editor).toBeEditable();
});

test("песочница имеет отдельный origin и не может обратиться к API сайта", async ({ page }) => {
  let apiCalls = 0;
  await page.route("**/api/v1/forbidden-sandbox-probe", (route) => {
    apiCalls++;
    return route.fulfill({ json: { private: "must not be accessible" } });
  });
  const target = new URL("/api/v1/forbidden-sandbox-probe", page.url()).href;
  await page.getByRole("textbox", { name: prompt, exact: true }).fill(
    "import js\nprint(js.self.origin)\ntry:\n" +
    `    await js.fetch('${target}')\n` +
    "except Exception:\n    print('network blocked')",
  );
  await page.getByRole("button", { name: "Запустить", exact: true }).click();
  const terminal = page.getByLabel("Терминал Python");
  await expect(terminal).toContainText("Программа завершена", { timeout: 45_000 });
  await expect(terminal.locator("pre")).toContainText("null");
  await expect(terminal.locator("pre")).toContainText("network blocked");
  expect(apiCalls).toBe(0);
});

test("Python поддерживает SQLite и асинхронный код из продвинутых уроков", async ({ page }) => {
  await page.getByRole("textbox", { name: prompt, exact: true }).fill(
    "import sqlite3\nimport asyncio\n" +
    "with sqlite3.connect(':memory:') as connection:\n" +
    "    print(connection.execute('SELECT 2 + 3').fetchone()[0])\n" +
    "await asyncio.sleep(0)\nprint('async ready')",
  );
  await page.getByRole("button", { name: "Запустить", exact: true }).click();
  const terminal = page.getByLabel("Терминал Python");
  await expect(terminal).toContainText("Программа завершена", { timeout: 45_000 });
  await expect(terminal.locator("pre")).toHaveText("5\nasync ready\n");
});
