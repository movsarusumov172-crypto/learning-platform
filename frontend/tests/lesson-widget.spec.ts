import { expect, test, type Page } from "@playwright/test";

const LESSON_URL = "/courses/p/lessons/l";
const WIDGET_TITLE = "Счётчик значений";

// Each probe tries to escape the sandbox and records whether the browser allowed it.
const PROBE_WIDGET_HTML = `
<p id='counter'>0</p>
<button id='increment'>+1</button>
<p id='probe'>pending</p>
<script>
  let count = 0;
  document.getElementById('increment').onclick = () => {
    count += 1;
    document.getElementById('counter').textContent = String(count);
  };
  const results = [];
  const attempt = (name, action) => {
    try {
      action();
      results.push(name + ':allowed');
    } catch (error) {
      results.push(name + ':blocked');
    }
  };
  attempt('cookie', () => document.cookie);
  attempt('parent', () => parent.document.title);
  attempt('storage', () => localStorage.length);
  attempt('parent-write', () => { parent.widgetEscaped = true; });
  attempt('top-navigation', () => { top.location.href = '/escaped'; });
  new Image().src = '/widget-probe-image';
  fetch('/widget-probe-fetch')
    .then(() => results.push('fetch:allowed'), () => results.push('fetch:blocked'))
    .finally(() => {
      document.getElementById('probe').textContent = results.join(' ');
    });
</script>`;

async function openLessonWithWidget(page: Page, html: string) {
  const path = {
    id: "p",
    title: "Python",
    status: "active",
    stages: [
      {
        id: "s",
        title: "Начало",
        lessons: [{ id: "l", title: "Переменные", status: "available" }],
      },
    ],
  };
  const lesson = {
    contract_version: "1.0",
    id: "l",
    path_id: "p",
    title: "Переменные",
    status: "in_progress",
    blocks: [
      { id: "t", type: "theory", content: { format: "markdown", body: "Значение меняется." } },
      {
        id: "w",
        type: "widget",
        content: {
          title: WIDGET_TITLE,
          description: "Нажимай кнопку и смотри, как меняется значение.",
          html,
          height: 240,
        },
      },
      { id: "q", type: "text_input", content: { prompt: "Что хранит переменная?" } },
    ],
  };
  await page.route("**/api/v1/learning-paths/p", (route) => route.fulfill({ json: path }));
  await page.route("**/api/v1/learning-paths/p/lessons/l/start", (route) =>
    route.fulfill({ json: lesson }),
  );
  await page.goto(LESSON_URL);
}

test.beforeEach(async ({ page }) => {
  await page.route("**/api/v1/auth/csrf", (route) =>
    route.fulfill({ json: { csrf_token: "test-token" } }),
  );
});

test("виджет работает в песочнице без доступа к странице, cookies и сети", async ({
  page,
  context,
  baseURL,
}) => {
  await context.addCookies([{ name: "learning_session", value: "secret-cookie", url: baseURL }]);
  const probeRequests: string[] = [];
  await page.route("**/widget-probe-*", (route) => {
    probeRequests.push(route.request().url());
    return route.fulfill({ body: "leaked" });
  });
  await openLessonWithWidget(page, PROBE_WIDGET_HTML);

  const frameElement = page.locator(`iframe[title="${WIDGET_TITLE}"]`);
  await expect(frameElement).toHaveAttribute("sandbox", "allow-scripts");
  await expect(frameElement).toHaveAttribute("srcdoc", /Content-Security-Policy/);
  await expect(page.getByText("Нажимай кнопку и смотри")).toBeVisible();

  const widget = page.frameLocator(`iframe[title="${WIDGET_TITLE}"]`);
  const probe = widget.locator("#probe");
  await expect(probe).not.toHaveText("pending");
  for (const check of ["cookie", "parent", "storage", "parent-write", "fetch"]) {
    await expect(probe).toContainText(`${check}:blocked`);
  }
  expect(probeRequests).toEqual([]);
  expect(await page.evaluate(() => "widgetEscaped" in window)).toBe(false);
  await expect(page).toHaveURL(new RegExp(`${LESSON_URL}$`));

  await widget.getByRole("button", { name: "+1" }).click();
  await expect(widget.locator("#counter")).toHaveText("1");
  await page.getByRole("button", { name: "Перезапустить" }).click();
  await expect(widget.locator("#counter")).toHaveText("0");
  await expect(page.getByLabel("Что хранит переменная?")).toBeVisible();
});

// String concatenation hides the URL from the backend checks; the browser must still block it.
const ESCAPE_ATTEMPTS = [
  { name: "якорная ссылка", html: "<a href='#step'>Уйти</a>", role: "link" },
  {
    name: "переход по адресу",
    html: `<button onclick="location['hr' + 'ef'] = 'htt' + 'p://escape.test/frame'">Уйти</button>`,
    role: "button",
  },
] as const;

for (const attempt of ESCAPE_ATTEMPTS) {
  test(`виджет не уводит свой фрейм: ${attempt.name}`, async ({ page, baseURL }) => {
    const escapedRequests: string[] = [];
    await page.route("http://escape.test/**", (route) => {
      escapedRequests.push(route.request().url());
      return route.fulfill({ body: "escaped" });
    });
    await openLessonWithWidget(page, attempt.html);
    const widget = page.frameLocator(`iframe[title="${WIDGET_TITLE}"]`);
    // The lesson page's frame-src policy is what stops the navigation; Chrome reports it.
    const blockedByPolicy = page.waitForEvent("console", {
      predicate: (message) => message.text().includes("frame-src 'none'"),
    });
    await widget.getByRole(attempt.role, { name: "Уйти" }).click();
    await blockedByPolicy;

    expect(escapedRequests).toEqual([]);
    const childFrameUrls = page
      .frames()
      .filter((frame) => frame !== page.mainFrame())
      .map((frame) => frame.url());
    expect(childFrameUrls.filter((url) => url.startsWith(baseURL ?? "http"))).toEqual([]);
    await expect(page).toHaveURL(new RegExp(`${LESSON_URL}$`));
  });
}

test("сломанный виджет показывает понятное состояние и перезапускается", async ({ page }) => {
  await openLessonWithWidget(page, "<script>throw new Error('broken widget');</script>");
  const alert = page.getByRole("alert").filter({ hasText: "не запустился" });
  await expect(alert).toBeVisible();
  await page.getByRole("button", { name: "Перезапустить" }).click();
  await expect(alert).toBeVisible();
  await expect(page.getByLabel("Что хранит переменная?")).toBeVisible();
});
