import { expect, test } from "@playwright/test";

test("наставник получает контекст и сохраняет вопрос при ошибке", async ({ page }) => {
  let unavailable = false;
  let sent: unknown;
  let csrfHeader: string | undefined;
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: "test-token" } }));
  await page.route("**/api/v1/guest-session", (route) => route.fulfill({ json: { status: "ready" } }));
  await page.route("**/api/v1/mentor/messages", (route) => {
    sent = route.request().postDataJSON();
    csrfHeader = route.request().headers()["x-csrf-token"];
    return unavailable
      ? route.fulfill({ status: 503, json: { error: { code: "mentor_unavailable" } } })
      : route.fulfill({ json: { answer: "Переменная хранит значение.", kind: "learning" } });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Открыть помощника" }).click();
  const message = page.getByLabel("Сообщение помощнику");
  await message.fill("Что такое переменная?");
  await message.press("Enter");
  await expect(page.getByText("Переменная хранит значение.")).toBeVisible();
  expect(sent).toEqual({ question: "Что такое переменная?", context: { page: "/", topic: "" } });
  expect(csrfHeader).toBe("test-token");
  unavailable = true;
  await message.fill("Ещё вопрос");
  await message.press("Enter");
  await expect(page.getByRole("region", { name: "Чат с помощником" }).getByRole("alert")).toContainText("временно недоступен");
  await expect(message).toHaveValue("Ещё вопрос");
});

test("наставник передаёт контекст урока, показывает ожидание и сохраняет вопрос при 429 и 503", async ({ page }) => {
  let release!: () => void;
  const wait = new Promise<void>((resolve) => { release = resolve; });
  let status = 429;
  const requests: { question: string; context: Record<string, string> }[] = [];
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: "token" } }));
  await page.route("**/api/v1/guest-session", (route) => route.fulfill({ json: { status: "ready" } }));
  await page.route("**/api/v1/mentor/messages", async (route) => {
    requests.push(route.request().postDataJSON());
    if (requests.length === 1) await wait;
    await route.fulfill({ status, json: { error: { code: "unavailable" } } });
  });
  await page.goto("/");
  await page.evaluate(() => {
    localStorage.setItem("learning-platform:onboarding:v1", JSON.stringify({ version: 1, category: "custom", topic: "Python", level: "beginner", goal: "Основы" }));
    history.pushState({}, "", "/courses/course-123/lessons/lesson-456");
  });
  await page.getByRole("button", { name: "Открыть помощника" }).click();
  const message = page.getByLabel("Сообщение помощнику");
  await message.fill("Помоги с уроком");
  await message.press("Enter");
  await expect(page.getByRole("status", { name: "Ответ загружается" })).toBeVisible();
  await expect(page.getByText("Помоги с уроком", { exact: true })).toBeVisible();
  await expect(message).toBeEmpty();
  await expect(message).toBeDisabled();
  release();
  const alert = page.getByRole("region", { name: "Чат с помощником" }).getByRole("alert");
  await expect(alert).toContainText("занят");
  await expect(message).toHaveValue("Помоги с уроком");
  expect(requests[0]).toEqual({ question: "Помоги с уроком", context: { page: "/courses/course-123/lessons/lesson-456", topic: "Python", path_id: "course-123", lesson_id: "lesson-456" } });
  status = 503;
  await message.press("Enter");
  await expect(alert).toContainText("временно недоступен");
  await expect(message).toHaveValue("Помоги с уроком");
});

test("наставник получает выбранную тему до сохранения курса", async ({ page }) => {
  let received: unknown;
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: "token" } }));
  await page.route("**/api/v1/guest-session", (route) => route.fulfill({ json: { status: "ready" } }));
  await page.route("**/api/v1/mentor/messages", (route) => { received = route.request().postDataJSON(); return route.fulfill({ json: { answer: "Учиться можно с основ.", kind: "learning" } }); });
  await page.goto("/onboarding?direction=custom&topic=Python");
  await expect(page.getByRole("heading", { name: "С какой точки начнём?" })).toBeVisible();
  await page.getByRole("button", { name: "Открыть помощника" }).click();
  await page.getByLabel("Сообщение помощнику").fill("С чего начать?");
  await page.getByRole("button", { name: "Отправить сообщение" }).click();
  await expect(page.getByText("Учиться можно с основ.")).toBeVisible();
  expect(received).toMatchObject({ context: { page: "/onboarding", topic: "Python" } });
});

test("наставника можно скрыть и вернуть", async ({ page }, testInfo) => {
  await page.goto("/");
  const pet = page.getByRole("button", { name: "Открыть помощника" });
  const rect = await pet.boundingBox();
  expect(rect).not.toBeNull();
  const viewport = page.viewportSize()!;
  expect(viewport.width - (rect!.x + rect!.width)).toBeLessThanOrEqual(12);
  if (testInfo.project.name === "mobile") {
    expect(rect!.width).toBeLessThanOrEqual(68);
    const nav = await page.getByRole("navigation", { name: "Основная навигация" }).boundingBox();
    expect(nav).not.toBeNull();
    expect(rect!.y + rect!.height).toBeLessThanOrEqual(nav!.y - 7);
    await pet.click();
    const panel = await page.getByRole("region", { name: "Чат с помощником" }).boundingBox();
    expect(panel).not.toBeNull();
    expect(panel!.y + panel!.height).toBeLessThanOrEqual(nav!.y);
    await page.getByRole("button", { name: "Скрыть наставника" }).click();
  } else {
    expect(rect!.width).toBeGreaterThan(68);
    // The direction-guide layout lifts the desktop assistant 40px above the bottom edge.
    expect(viewport.height - (rect!.y + rect!.height)).toBeLessThanOrEqual(52);
    await pet.click({ button: "right" });
    await page.getByRole("menuitem", { name: "Скрыть наставника" }).click();
  }
  await expect(page.getByRole("button", { name: "Открыть помощника" })).toHaveCount(0);
  await page.getByRole("button", { name: "Вернуть наставника" }).click();
  await expect(page.getByRole("button", { name: "Открыть помощника" })).toBeVisible();
});
