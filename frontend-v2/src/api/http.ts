/** HTTP access to the platform backend at /api/v1, with CSRF and readable errors. */

const API_BASE = "/api/v1";
const REQUEST_TIMEOUT_MS = 90_000;

const MESSAGES: Record<string, string> = {
  generation_unavailable:
    "Курс по этой теме сейчас не собрать. Попробуй позже или выбери направление.",
  lesson_generating: "Урок ещё готовится. Откроем его автоматически через несколько секунд.",
  assessment_unavailable: "Проверка ответов временно недоступна. Ответы остались в форме.",
  mentor_unavailable: "Наставник сейчас не отвечает. Попробуй ещё раз через минуту.",
  mentor_busy: "Наставник занят другими вопросами. Попробуй через несколько секунд.",
  guest_session_required: "Сессия закончилась. Обнови страницу, чтобы начать заново.",
  account_session_required: "Сессия закончилась. Войди снова.",
  path_not_found: "Курс не найден.",
  lesson_not_found: "Урок не найден.",
  lesson_locked: "Сначала пройди предыдущий урок.",
  lesson_completed: "Этот урок уже пройден.",
  diagnostic_required: "Сначала пройди проверку знаний.",
  diagnostic_unavailable: "Проверка знаний временно недоступна. Ответы остались в форме.",
  diagnostic_busy: "Проверка знаний занята. Попробуй через несколько секунд.",
  diagnostic_choice_not_allowed: "Этот уровень сейчас недоступен. Обнови проверку знаний.",
  invalid_answers: "Сервис не смог принять ответы. Проверь их и попробуй снова.",
  incomplete_submission: "Ответь на все задания урока перед проверкой.",
  invalid_credentials: "Неверная почта или пароль.",
  invalid_code: "Код неверен или устарел. Запроси письмо ещё раз.",
  invalid_request: "Проверь заполнение полей.",
  already_authenticated: "Ты уже вошёл в аккаунт. Чтобы сменить его, сначала выйди.",
  rate_limited: "Слишком много попыток. Попробуй позже.",
  auth_unavailable: "Вход и регистрация на сервере сейчас выключены.",
  email_unavailable: "Отправка писем на сервере сейчас выключена.",
  email_delivery_failed: "Не удалось отправить письмо. Попробуй позже.",
  csrf_invalid: "Не удалось подтвердить сессию. Обнови страницу.",
  origin_not_allowed: "Сервер не принимает запросы с этого адреса.",
};
const FALLBACK_MESSAGE = "Сервис временно недоступен. Попробуй ещё раз.";

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(
    code: string,
    message: string,
    status: number,
  ) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function invalidResponse(what: string): ApiError {
  return new ApiError("invalid_response", `Сервер вернул ${what} в неожиданном формате.`, 0);
}

async function readError(response: Response): Promise<ApiError> {
  const payload: unknown = await response.json().catch(() => null);
  const code =
    isRecord(payload) && isRecord(payload.error) && typeof payload.error.code === "string"
      ? payload.error.code
      : `http_${response.status}`;
  return new ApiError(code, MESSAGES[code] ?? FALLBACK_MESSAGE, response.status);
}

let csrfToken: string | null = null;
let csrfRequest: Promise<string | null> | null = null;

/** A CSRF token, or null when the server runs without accounts (guests need none). */
async function loadCsrf(): Promise<string | null> {
  const response = await fetch(`${API_BASE}/auth/csrf`, {
    cache: "no-store",
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  if (!response.ok) {
    const error = await readError(response);
    if (error.code === "auth_unavailable") return null;
    throw error;
  }
  const payload: unknown = await response.json();
  if (!isRecord(payload) || typeof payload.csrf_token !== "string") {
    throw invalidResponse("ключ сессии");
  }
  return payload.csrf_token;
}

async function getCsrf(): Promise<string | null> {
  // StrictMode and simultaneous actions must share the token and its cookie.
  if (!csrfRequest) csrfRequest = loadCsrf();
  try {
    return await csrfRequest;
  } finally {
    csrfRequest = null;
  }
}

type RequestOptions = { method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown };

function send(path: string, options: RequestOptions, csrf: string | null): Promise<Response> {
  const headers = new Headers();
  if (options.body !== undefined) headers.set("Content-Type", "application/json");
  if (csrf) headers.set("X-CSRF-Token", csrf);
  return fetch(`${API_BASE}${path}`, {
    method: options.method ?? "GET",
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
    cache: "no-store",
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
}

/** Calls the API; returns the parsed JSON body, or undefined for an empty response. */
export async function api<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const unsafe = (options.method ?? "GET") !== "GET";
  if (unsafe && csrfToken === null) csrfToken = await getCsrf();
  let response = await send(path, options, unsafe ? csrfToken : null);
  if (unsafe && response.status === 403) {
    const error = await readError(response.clone());
    if (error.code === "csrf_invalid") {
      csrfToken = await getCsrf();
      response = await send(path, options, csrfToken);
    }
  }
  if (!response.ok) throw await readError(response);
  // A login or logout changes the session the CSRF token belongs to.
  if (path.startsWith("/auth/")) csrfToken = null;
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function errorText(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof DOMException && error.name === "TimeoutError") {
    return "Сервер долго не отвечает. Попробуй ещё раз.";
  }
  return FALLBACK_MESSAGE;
}
