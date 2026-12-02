import { expect, test } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.route("**/api/v1/auth/csrf", (route) => route.fulfill({ json: { csrf_token: "test-token" } }));
});

test("custom topic: validation, back navigation and saved draft after reload", async ({
  page,
}) => {
  await page.goto("/onboarding?direction=custom");
  await expect(
    page.getByRole("heading", { name: "В какую тему погрузимся?" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Продолжить" })).toBeDisabled();
  await page
    .getByLabel("Чему ты хочешь научиться?")
    .fill("Устройство автомобильного двигателя");
  await page.getByRole("button", { name: "Продолжить" }).click();
  await page.getByLabel("Начинаю с нуля").check();
  await page.getByRole("button", { name: "Продолжить" }).click();
  await page.getByLabel("Твоя цель").fill("Понять принцип работы двигателя");
  await page.getByRole("button", { name: "Назад" }).click();
  await expect(page.getByLabel("Начинаю с нуля")).toBeChecked();
  await page.getByRole("button", { name: "Продолжить" }).click();
  await expect(page.getByLabel("Твоя цель")).toHaveValue(
    "Понять принцип работы двигателя",
  );
  await page.getByRole("button", { name: "Сохранить пожелания" }).click();
  await expect(
    page.getByRole("button", { name: "Сформировать курс" }),
  ).toBeVisible();
  await page.goto("/onboarding");
  await expect(
    page.getByRole("heading", { name: "Пожелания сохранены" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Изменить пожелания" }).click();
  await expect(page.getByLabel("Чему ты хочешь научиться?")).toHaveValue(
    "Устройство автомобильного двигателя",
  );
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
});

test("the homepage topic carries into onboarding and skips duplicate entry", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("textbox", { name: "Что хочешь изучить?" })
    .fill("  История Алматы  ");
  await page.getByRole("button", { name: "Начать", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "С какой точки начнём?" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Назад" }).click();
  await expect(page.getByLabel("Чему ты хочешь научиться?")).toHaveValue(
    "История Алматы",
  );
});

test("landing topic opens reusable onboarding with a selectable or custom subject", async ({
  page,
}) => {
  await page.route("**/api/v1/directions", (route) =>
    route.fulfill({
      json: {
        directions: [
          {
            id: "programming",
            title: "Программирование",
            specializations: [{ id: "python", title: "Python" }],
          },
        ],
      },
    }),
  );
  await page.goto("/");
  await page.getByRole("link", { name: /Программирование/ }).click();
  await page.getByRole("button", { name: "Python", exact: true }).click();
  await expect(page.getByLabel("Тема обучения", { exact: true })).toHaveValue(
    "Python",
  );
  await page
    .getByLabel("Тема обучения", { exact: true })
    .fill("Go для веб-разработки");
  await page.getByRole("button", { name: "Продолжить" }).click();
  await expect(
    page.getByRole("heading", { name: "С какой точки начнём?" }),
  ).toBeVisible();
});

test("corrupted local draft does not break onboarding", async ({ page }) => {
  await page.addInitScript(() =>
    localStorage.setItem("learning-platform:onboarding:v1", "{broken"),
  );
  await page.goto("/onboarding");
  await expect(
    page.getByRole("heading", { name: "Что тебе интересно?" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Продолжить" })).toBeDisabled();
});

test("the trial opens the first available lesson of the generated course", async ({
  page,
}) => {
  const requestBody = {
    direction_id: null,
    specialization_id: null,
    custom_topic: "История Алматы",
    current_level: "beginner",
    diagnostic_level: null,
    learning_goal: "Разобраться в истории города",
  };
  const path = {
    id: "history-path",
    title: "Алматы: история города",
    topic: requestBody.custom_topic,
    current_level: requestBody.current_level,
    learning_goal: requestBody.learning_goal,
    status: "active",
    stages: [
      {
        id: "intro",
        title: "Происхождение города",
        lessons: [
          { id: "archaeology", title: "Археология", status: "locked" },
          {
            id: "city-origin",
            title: "Как появился город",
            status: "available",
          },
        ],
      },
    ],
  };
  await page.route("**/api/v1/learning-paths", async (route) => {
    expect(route.request().method()).toBe("POST");
    expect(route.request().postDataJSON()).toEqual(requestBody);
    await route.fulfill({
      json: { ...path, status: "generating", stages: [] },
    });
  });
  let releaseCourse = () => {};
  const waitForCourse = new Promise<void>((resolve) => {
    releaseCourse = resolve;
  });
  await page.route("**/api/v1/learning-paths/history-path", async (route) => {
    await waitForCourse;
    await route.fulfill({ json: path });
  });
  await page.route(
    "**/api/v1/learning-paths/history-path/lessons/city-origin/start",
    async (route) => {
      expect(route.request().method()).toBe("POST");
      await route.fulfill({
        json: {
          contract_version: "1.0",
          id: "city-origin",
          path_id: "history-path",
          title: "Как появился город",
          status: "in_progress",
          blocks: [
            {
              id: "intro-theory",
              type: "theory",
              content: {
                format: "markdown",
                body: "Изучаем первые сведения об Алматы.",
              },
            },
          ],
        },
      });
    },
  );
  await page.goto("/onboarding?direction=custom&topic=История%20Алматы");
  await page.getByLabel("Начинаю с нуля").check();
  await page.getByRole("button", { name: "Продолжить" }).click();
  await page.getByLabel("Твоя цель").fill(requestBody.learning_goal);
  await page.getByRole("button", { name: "Сохранить пожелания" }).click();
  const trial = page.getByRole("link", { name: "Попробовать курс" });
  const registration = page.getByRole("link", { name: "Создать аккаунт" });
  await expect(trial).toHaveCount(0);
  await expect(registration).toHaveCount(0);
  await page.getByRole("button", { name: "Сформировать курс" }).click();
  await expect(page.getByText("Формируем курс по твоей теме…")).toBeVisible();
  await expect(trial).toHaveCount(0);
  await expect(registration).toHaveCount(0);
  releaseCourse();
  await expect(page.getByRole("heading", { name: path.title })).toBeVisible();
  await expect(trial).toBeVisible();
  await expect(registration).toHaveCount(0);
  await trial.click();
  await expect(
    page.getByText("Изучаем первые сведения об Алматы."),
  ).toBeVisible();
  await page.goto("/onboarding");
  await expect(trial).toBeVisible();
  await expect(registration).toHaveCount(0);
});

test("registration follows course generation and the mascot reacts to password focus", async ({
  page,
}) => {
  await page.goto("/auth/register");
  await expect(
    page.getByRole("link", { name: "Перейти к маршруту", exact: true }),
  ).toBeVisible();
  await expect(page.getByLabel("Пароль", { exact: true })).toHaveCount(0);

  await page.route("**/api/v1/learning-paths", (route) =>
    route.fulfill({
      json: {
        id: "python-path",
        title: "Основы Python",
        status: "active",
        stages: [],
      },
    }),
  );
  await page.route("**/api/v1/learning-paths/python-path/progress", (route) =>
    route.fulfill({ json: { completed_lessons: 1, total_lessons: 2 } }),
  );
  await page.goto("/onboarding?direction=custom&topic=Python");
  await expect(page.getByRole("link", { name: "Создать аккаунт" })).toHaveCount(
    0,
  );
  await page.getByLabel("Начинаю с нуля").check();
  await page.getByRole("button", { name: "Продолжить" }).click();
  await page.getByLabel("Твоя цель").fill("Написать небольшую программу");
  await page.getByRole("button", { name: "Сохранить пожелания" }).click();
  await expect(page.getByRole("link", { name: "Создать аккаунт" })).toHaveCount(
    0,
  );
  await page.getByRole("button", { name: "Сформировать курс" }).click();
  await page.getByRole("link", { name: "Создать аккаунт" }).click();

  const mascot = page.locator(".auth-mascot");
  await expect(mascot).toHaveAttribute("data-eyes", "open");
  const password = page.getByLabel("Пароль", { exact: true });
  await password.fill("sample-password");
  await page.getByLabel("Имя", { exact: true }).fill("Анна");
  await page.getByLabel("Повтори пароль").fill("sample-password");
  await expect(mascot).toHaveAttribute("data-eyes", "closed");
  await expect(mascot.locator(".auth-mascot-sprite")).toHaveCSS(
    "background-position",
    "100% 100%",
  );
  await page.getByRole("button", { name: "Показать пароль" }).click();
  await expect(password).toHaveAttribute("type", "text");
  await page.getByLabel("Электронная почта").focus();
  await expect(mascot).toHaveAttribute("data-eyes", "open");

  await page.route("**/api/v1/auth/register", (route) => route.fulfill({ status: 503, json: { error: { code: "auth_unavailable" } } }));
  await page.getByLabel("Электронная почта").fill("student@example.com");
  await page.getByRole("button", { name: "Получить код" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toHaveText(
    "Вход и регистрация временно недоступны.",
  );
  await expect(
    page.getByText("Уже есть аккаунт?", { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Продолжить через VK ID" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Продолжить через Google" }),
  ).toBeVisible();
  await page
    .getByRole("main")
    .getByRole("link", { name: "Войти", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Войти в аккаунт" }),
  ).toBeVisible();
  await page.goto("/auth/verify");
  await expect(page.getByLabel("Код из письма")).toHaveAttribute(
    "autocomplete",
    "one-time-code",
  );
  await page.getByLabel("Код из письма").fill("12a345");
  await expect(page.getByLabel("Код из письма")).toHaveValue("12345");
});
