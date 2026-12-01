const base = "/api/v1/auth";

export class ApiFailure extends Error {
  constructor(readonly code: string, message: string, readonly status: number) { super(message); }
}

const messages: Record<string, string> = {
  invalid_code: "Код неверен или недоступен. Подтверди регистрацию в том же браузере, где запросил письмо.",
  invalid_credentials: "Неверная почта или пароль.",
  account_session_required: "Сессия закончилась. Войди снова.",
  csrf_invalid: "Не удалось подтвердить сессию. Обнови страницу и попробуй снова.",
  origin_not_allowed: "Сервис не разрешает запрос с этого адреса.",
  path_not_found: "Курс не найден или недоступен.",
  lesson_not_found: "Урок не найден или недоступен.",
  already_authenticated: "Чтобы создать другой аккаунт, сначала выйди из текущего.",
  invalid_request: "Проверь данные и подтверждение пароля.",
  rate_limited: "Слишком много попыток. Попробуй позже.",
  auth_busy: "Сервис занят. Попробуй через небольшую паузу.",
  auth_unavailable: "Вход и регистрация временно недоступны.",
  email_unavailable: "Отправка письма временно недоступна.",
  email_delivery_failed: "Не удалось отправить письмо. Попробуй позже.",
};
function isRecord(value: unknown): value is Record<string, unknown> { return typeof value === "object" && value !== null; }
export async function failure(response: Response): Promise<ApiFailure> {
  const payload: unknown = await response.clone().json().catch(() => null);
  const code = isRecord(payload) && isRecord(payload.error) && typeof payload.error.code === "string" ? payload.error.code : "http_error";
  return new ApiFailure(code, messages[code] ?? "Сервис временно недоступен. Попробуй ещё раз.", response.status);
}
export async function refreshCsrf(signal?: AbortSignal): Promise<string> {
  const response = await fetch(`${base}/csrf`, { credentials: "include", cache: "no-store", signal });
  if (!response.ok) throw await failure(response);
  const value: unknown = await response.json();
  if (!isRecord(value) || typeof value.csrf_token !== "string" || !value.csrf_token) throw new ApiFailure("invalid_response", "Не удалось подтвердить сессию. Попробуй ещё раз.", 0);
  return value.csrf_token;
}

/** Auth-disabled Backend cannot have account sessions, so guest learning remains available. */
export async function secureFetch(url: string, init: RequestInit, options?: { allowGuestWithoutAuth?: boolean }): Promise<Response> {
  const signal = init.signal ?? undefined;
  let token: string | undefined;
  try { token = await refreshCsrf(signal); }
  catch (error) {
    if (!(options?.allowGuestWithoutAuth && error instanceof ApiFailure && error.status === 503 && error.code === "auth_unavailable")) throw error;
  }
  const send = (csrf?: string) => {
    const headers = new Headers(init.headers);
    if (csrf) headers.set("X-CSRF-Token", csrf);
    return fetch(url, { ...init, headers, credentials: "include", cache: "no-store" });
  };
  let response = await send(token);
  if (response.status === 403 && (await failure(response)).code === "csrf_invalid") {
    token = await refreshCsrf(signal);
    response = await send(token);
  }
  return response;
}
export async function authPost(route: "register" | "verify-email" | "login", body: object): Promise<boolean> {
  const response = await secureFetch(`${base}/${route}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(30_000) });
  if (!response.ok) throw await failure(response);
  if (route !== "register") {
    try { await refreshCsrf(AbortSignal.timeout(30_000)); }
    catch { return false; }
  }
  return true;
}
