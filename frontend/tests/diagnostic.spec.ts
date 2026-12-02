import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/blocks/*/workspace", (route) => route.fulfill({
    json: { widget: { kind: "python", starter_code: "", stdin: "" }, answer: null, result: null },
  }));
});

test("выбор остаться после третьей проверки открывает уроки курса", async ({ page }) => {
  let choiceAccepted = false;
  let diagnosticStarts = 0;
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({
    json: { csrf_token: "test-token" },
  }));
  await page.route("**/api/v1/learning-paths/p/diagnostics/state", (route) => route.fulfill({
    json: {
      status: choiceAccepted ? "completed" : "decision_required",
      level: "normal", completed_lessons: 3, lesson_access: choiceAccepted,
      warning: null, suggest_lower_level: !choiceAccepted,
      allowed_levels: choiceAccepted ? [] : ["easy", "stay"], decision_lesson_id: "d3",
    },
  }));
  await page.route("**/api/v1/learning-paths/p/diagnostics/d3/level-choice", (route) => {
    expect(route.request().postDataJSON()).toEqual({ level: "stay" });
    choiceAccepted = true;
    return route.fulfill({ json: { selected_level: "stay", path_id: null } });
  });
  await page.route("**/api/v1/learning-paths/p/diagnostics", (route) => {
    diagnosticStarts++;
    return route.fulfill({ status: 409, json: { error: { code: "diagnostic_complete" } } });
  });
  await page.route("**/api/v1/learning-paths/p", (route) => route.fulfill({
    json: {
      id: "p", title: "Python", status: "active",
      stages: [{
        id: "s", title: "Первый этап",
        lessons: [{ id: "l", title: "Первый урок", status: "available" }],
      }],
    },
  }));
  await page.goto("/courses/p/diagnostics");
  await page.getByRole("button", { name: "Остаться на текущем уровне" }).click();
  await expect(page.getByText("Теперь можно переходить к урокам курса.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Перейти к первому доступному уроку" }))
    .toHaveAttribute("href", "/courses/p/lessons/l");
  expect(diagnosticStarts).toBe(0);
});

test("после завершения проверки можно открыть следующий урок диагностики", async ({ page }) => {
  let completed = 0;
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({
    json: { csrf_token: "test-token" },
  }));
  await page.route("**/api/v1/learning-paths/p/diagnostics/state", (route) => route.fulfill({
    json: {
      status: "ready", level: "normal", completed_lessons: completed, lesson_access: false,
      warning: null, suggest_lower_level: false, allowed_levels: [], decision_lesson_id: null,
    },
  }));
  const blocks = Array.from({ length: 7 }, (_, index) => ({
    id: `q${index + 1}`, type: "practice",
    content: { prompt: `Задание ${index + 1}`, language: "python" },
  }));
  await page.route("**/api/v1/learning-paths/p/diagnostics", (route) => route.fulfill({
    json: {
      contract_version: "1.0", id: `d${completed}`, path_id: "p", title: "Проверка уровня",
      status: "in_progress", blocks,
    },
  }));
  const result = {
    lesson_id: "d0", level: "normal", lesson_number: 1, incorrect_count: 0,
    results: blocks.map((block) => ({ block_id: block.id, is_correct: true })),
    warning: null, suggest_lower_level: false, allowed_levels: [],
  };
  await page.route("**/api/v1/learning-paths/p/diagnostics/d0/submissions", (route) => {
    return route.fulfill({ json: result });
  });
  await page.route("**/api/v1/learning-paths/p/diagnostics/d0/complete", (route) => {
    completed = 1;
    return route.fulfill({ json: result });
  });
  await page.goto("/courses/p/diagnostics");
  for (let index = 1; index <= 7; index++) {
    await page.getByLabel(`Задание ${index}`, { exact: true }).fill("print(1)");
  }
  await page.getByRole("button", { name: "Проверить ответы", exact: true }).click();
  await page.getByRole("button", { name: "Завершить диагностический урок" }).click();
  await expect(page.getByText("Завершено уроков: 1 из 3.")).toBeVisible();
  await page.getByRole("button", { name: "Продолжить диагностику" }).click();
  await expect(page.getByText(/урок 2 из 3 · 7 заданий/)).toBeVisible();
  await expect(page.getByLabel("Задание 1", { exact: true })).toHaveValue("");
});

test("семь заданий, «Не знаю», повторная проверка и выбор уровня от backend", async ({ page }) => {
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: "test-token" } }));
  let stateReads = 0;
  let choiceAccepted = false;
  await page.route("**/api/v1/learning-paths/lower-path/diagnostics/state", (route) => route.fulfill({ json: { status: "ready", level: "easy", completed_lessons: 0, lesson_access: false, warning: null, suggest_lower_level: false, allowed_levels: [], decision_lesson_id: null } }));
  await page.route("**/api/v1/learning-paths/p/diagnostics/state", (route) => {
    stateReads++;
    if (choiceAccepted) return route.fulfill({ json: { status: "ready", level: "easy", completed_lessons: 0, lesson_access: false, warning: null, suggest_lower_level: false, allowed_levels: [], decision_lesson_id: null } });
    const decision = stateReads >= 3;
    return route.fulfill({ json: decision
      ? { status: "decision_required", level: "normal", completed_lessons: 2, lesson_access: false, warning: "Возможно, этот уровень пока сложноват.", suggest_lower_level: true, allowed_levels: ["easy", "stay"], decision_lesson_id: "d" }
      : { status: "ready", level: "normal", completed_lessons: 1, lesson_access: false, warning: null, suggest_lower_level: false, allowed_levels: [], decision_lesson_id: null } });
  });
  const blocks = Array.from({ length: 7 }, (_, index) => ({
    id: `q${index + 1}`, type: "multiple_choice", content: { prompt: `Вопрос ${index + 1}`, options: [{ id: "a", text: `Вариант А ${index + 1}` }, { id: "b", text: `Вариант Б ${index + 1}` }] },
  }));
  await page.route("**/api/v1/learning-paths/p/diagnostics", (route) => route.fulfill({ json: { contract_version: "1.0", id: "d", path_id: "p", title: "Проверка уровня", status: "in_progress", blocks } }));
  let release!: () => void;
  const waiting = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/api/v1/learning-paths/p/diagnostics/d/submissions", async (route) => {
    await waiting;
    await route.fulfill({ json: { lesson_id: "d", level: "normal", lesson_number: 2, status: "in_progress", incorrect_count: 4, results: blocks.map((block, index) => ({ block_id: block.id, is_correct: index >= 4 })), warning: "Повтори тему", suggest_lower_level: false, allowed_levels: [] } });
  });
  await page.route("**/api/v1/learning-paths/p/diagnostics/d/complete", (route) => route.fulfill({ json: { lesson_id: "d", level: "normal", lesson_number: 2, status: "completed", incorrect_count: 4, results: blocks.map((block, index) => ({ block_id: block.id, is_correct: index >= 4 })), warning: "Повтори тему", suggest_lower_level: true, allowed_levels: ["easy", "stay"] } }));
  await page.route("**/api/v1/learning-paths/p/diagnostics/d/level-choice", (route) => { choiceAccepted = true; return route.fulfill({ json: { selected_level: "easy", path_id: "lower-path" } }); });
  await page.route("**/api/v1/learning-paths/lower-path/diagnostics", (route) => route.fulfill({ json: { contract_version: "1.0", id: "d2", path_id: "lower-path", title: "Проверка уровня", status: "in_progress", blocks } }));
  await page.goto("/courses/p/diagnostics");
  await expect(page.getByText(/нормальный уровень · урок 2 из 3 · 7 заданий/i)).toBeVisible();
  await expect(page.getByText("Ответов: 0 из 7")).toBeVisible();
  for (let index = 1; index <= 6; index++) await page.getByLabel(`Вариант А ${index}`).check();
  await page.getByRole("button", { name: "Не знаю" }).last().click();
  await expect(page.getByText("Ответов: 7 из 7")).toBeVisible();
  await page.getByRole("button", { name: "Проверить ответы" }).click();
  await expect(page.getByText(/Сохраняем результат/)).toBeVisible();
  release();
  await expect(page.getByText("Ошибочных заданий: 4 из 7.")).toBeVisible();
  await page.getByRole("button", { name: "Завершить диагностический урок" }).click();
  await expect(page.getByRole("heading", { name: "Как продолжим?" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Перейти на лёгкий уровень" })).toBeVisible();
  await page.getByRole("button", { name: "Перейти на лёгкий уровень" }).click();
  await expect(page).toHaveURL(/\/courses\/lower-path\/diagnostics\?level=easy/);
  await expect(page.getByText("лёгкий уровень · урок 1 из 3 · 7 заданий")).toBeVisible();
});

test("ошибка AI сохраняет письменные ответы в форме", async ({ page }) => {
  await page.route("**/api/v1/learning-paths/p/diagnostics/state", (route) => route.fulfill({
    json: {
      status: "ready", level: "normal", completed_lessons: 0, lesson_access: false,
      warning: null, suggest_lower_level: false, allowed_levels: [], decision_lesson_id: null,
    },
  }));
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({
    json: { csrf_token: "test-token" },
  }));
  const blocks = Array.from({ length: 7 }, (_, index) => ({
    id: `q${index + 1}`,
    type: "practice",
    content: { prompt: `Задание ${index + 1}`, language: "python" },
  }));
  await page.route("**/api/v1/learning-paths/p/diagnostics", (route) => route.fulfill({
    json: {
      contract_version: "1.0", id: "d", path_id: "p", title: "Проверка уровня",
      status: "in_progress", blocks,
    },
  }));
  await page.route("**/api/v1/learning-paths/p/diagnostics/d/submissions", (route) => {
    return route.fulfill({
      status: 503,
      json: { error: { code: "diagnostic_unavailable", message: "Unavailable", details: {} } },
    });
  });
  await page.goto("/courses/p/diagnostics");
  await expect(page.getByLabel("Задание 1", { exact: true })).toBeVisible();
  for (let index = 1; index <= 7; index++) {
    await page.getByLabel(`Задание ${index}`, { exact: true }).fill("print(1)");
  }
  await page.getByRole("button", { name: "Проверить ответы", exact: true }).click();
  await expect(page.getByRole("alert").filter({ hasText: "AI-проверка" }))
    .toContainText("Ответы остались в форме");
  await expect(page.getByLabel("Задание 1", { exact: true })).toHaveText("print(1)");
  await expect(page.getByRole("button", { name: "Проверить ответы", exact: true })).toBeEnabled();
});
