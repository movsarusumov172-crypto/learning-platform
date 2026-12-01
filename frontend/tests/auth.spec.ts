import { expect, test } from "@playwright/test";

test("регистрация и подтверждение используют CSRF и передают поля без хранения пароля", async ({ page }) => {
  const requests: { url: string; token?: string; data: unknown }[] = [];
  let csrf = 0;
  await page.addInitScript(() => localStorage.setItem("learning-platform:onboarding:v1", JSON.stringify({ version: 1, category: "custom", topic: "Python", level: "beginner", goal: "Учиться", pathId: "path", courseReady: true })));
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: `token-${++csrf}` } }));
  await page.route(/\/api\/v1\/auth\/(register|verify-email)$/, (route) => {
    requests.push({ url: route.request().url(), token: route.request().headers()["x-csrf-token"], data: route.request().postDataJSON() });
    return route.fulfill({ status: route.request().url().endsWith("register") ? 202 : 200, json: { status: "accepted" } });
  });
  await page.goto("/auth/register");
  await page.getByLabel("Имя", { exact: true }).fill("Анна");
  await page.getByLabel("Электронная почта").fill("anna@example.com");
  await page.getByLabel("Пароль", { exact: true }).fill("very-long-password");
  await page.getByLabel("Повтори пароль").fill("very-long-password");
  await page.getByRole("button", { name: "Получить код" }).click();
  await page.waitForURL("**/auth/verify");
  expect(requests[0]).toMatchObject({ token: "token-1", data: { name: "Анна", email: "anna@example.com", password: "very-long-password", password_confirmation: "very-long-password" } });
  await page.getByLabel("Электронная почта").fill("anna@example.com");
  await page.getByLabel("Код из письма").fill("012345");
  await page.getByRole("button", { name: "Подтвердить код" }).click();
  await page.waitForURL("**/onboarding");
  expect(requests[1]).toMatchObject({ token: "token-2", data: { email: "anna@example.com", code: "012345" } });
  expect(csrf).toBe(3);
  const stored = await page.evaluate(() => JSON.stringify({ local: { ...localStorage }, session: { ...sessionStorage } }));
  expect(stored).not.toContain("very-long-password");
  expect(stored).not.toContain("012345");
});

test("учебный запрос обновляет устаревший CSRF один раз", async ({ page }) => {
  let csrf = 0;
  let posts = 0;
  const tokens: (string | undefined)[] = [];
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: `token-${++csrf}` } }));
  await page.route("**/api/v1/learning-paths", (route) => {
    tokens.push(route.request().headers()["x-csrf-token"]);
    posts++;
    return posts === 1 ? route.fulfill({ status: 403, json: { error: { code: "csrf_invalid" } } }) : route.fulfill({ json: { id: "p", title: "Python", status: "active", stages: [] } });
  });
  await page.route("**/api/v1/learning-paths/p/progress", (route) => route.fulfill({ json: { completed_lessons: 0, total_lessons: 0 } }));
  await page.goto("/onboarding?direction=custom&topic=Python");
  await page.getByLabel("Начинаю с нуля").check();
  await page.getByRole("button", { name: "Продолжить" }).click();
  await page.getByLabel("Твоя цель").fill("Изучить основы");
  await page.getByRole("button", { name: "Сохранить пожелания" }).click();
  await page.getByRole("button", { name: "Сформировать курс" }).click();
  await expect(page.getByRole("heading", { name: "Python", exact: true })).toBeVisible();
  expect(tokens).toEqual(["token-1", "token-2"]);
});

test("вход показывает ошибку backend и не раскрывает ответ", async ({ page }) => {
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: "token" } }));
  await page.route("**/api/v1/auth/login", (route) => route.fulfill({ status: 401, json: { error: { code: "invalid_credentials" } } }));
  await page.goto("/auth/login");
  await page.getByLabel("Электронная почта").fill("anna@example.com");
  await page.getByLabel("Пароль", { exact: true }).fill("bad-password");
  await page.getByRole("button", { name: "Войти", exact: true }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Неверная почта или пароль");
});

test("после входа обновляется токен сессии", async ({ page }) => {
  let csrf = 0;
  let body: unknown;
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: `token-${++csrf}` } }));
  await page.route("**/api/v1/auth/login", (route) => { body = route.request().postDataJSON(); return route.fulfill({ json: { name: "Анна", email: "anna@example.com" } }); });
  await page.goto("/auth/login");
  await page.getByLabel("Электронная почта").fill("anna@example.com");
  await page.getByLabel("Пароль", { exact: true }).fill("very-long-password");
  await page.getByLabel("Запомнить меня").check();
  await page.getByRole("button", { name: "Войти", exact: true }).click();
  await page.waitForURL(/\/$/);
  expect(body).toEqual({ email: "anna@example.com", password: "very-long-password", remember_me: true });
  expect(csrf).toBe(2);
});

test("повтор с неверным CSRF ограничен одной попыткой", async ({ page }) => {
  let csrf = 0;
  let posts = 0;
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: `token-${++csrf}` } }));
  await page.route("**/api/v1/auth/login", (route) => { posts++; return route.fulfill({ status: 403, json: { error: { code: "csrf_invalid" } } }); });
  await page.goto("/auth/login");
  await page.getByLabel("Электронная почта").fill("anna@example.com");
  await page.getByLabel("Пароль", { exact: true }).fill("very-long-password");
  await page.getByRole("button", { name: "Войти", exact: true }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("Не удалось подтвердить сессию");
  expect(posts).toBe(2);
  expect(csrf).toBe(2);
});

test("гостевое обучение работает при отключённой авторизации backend", async ({ page }) => {
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ status: 503, json: { error: { code: "auth_unavailable" } } }));
  let csrfHeader: string | undefined;
  await page.route("**/api/v1/learning-paths", (route) => {
    csrfHeader = route.request().headers()["x-csrf-token"];
    return route.fulfill({ json: { id: "p", title: "Python", status: "active", stages: [] } });
  });
  await page.route("**/api/v1/learning-paths/p/progress", (route) => route.fulfill({ json: { completed_lessons: 0, total_lessons: 0 } }));
  await page.goto("/onboarding?direction=custom&topic=Python");
  await page.getByLabel("Начинаю с нуля").check();
  await page.getByRole("button", { name: "Продолжить" }).click();
  await page.getByLabel("Твоя цель").fill("Изучить основы");
  await page.getByRole("button", { name: "Сохранить пожелания" }).click();
  await page.getByRole("button", { name: "Сформировать курс" }).click();
  await expect(page.getByRole("heading", { name: "Python", exact: true })).toBeVisible();
  expect(csrfHeader).toBeUndefined();
});
