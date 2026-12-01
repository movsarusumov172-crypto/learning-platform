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

