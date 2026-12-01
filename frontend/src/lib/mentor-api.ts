import { draftKey, readDraft } from "./onboarding";
import { getMentorTopic } from "./mentor-context";
import { secureFetch } from "./auth-api";

export class MentorError extends Error {}

async function json(response: Response): Promise<unknown> {
  return response.json().catch(() => null);
}
function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
function failure(status: number): MentorError {
  if (status === 429) return new MentorError("Наставник сейчас занят. Попробуй ещё раз чуть позже.");
  if (status === 401 || status === 403) return new MentorError("Не удалось подтвердить сессию. Обнови страницу и попробуй снова.");
  if (status === 404) return new MentorError("Не удалось найти курс или подключить наставника. Обнови страницу и попробуй снова.");
  return new MentorError("Наставник временно недоступен. Попробуй ещё раз позже.");
}

export async function askMentor(question: string): Promise<string> {
  const signal = AbortSignal.timeout(90_000);
  const options = { credentials: "same-origin" as const, cache: "no-store" as const, signal };
  try {
    const headers = { "Content-Type": "application/json" };
    const session = await secureFetch("/api/v1/guest-session", { ...options, method: "POST", headers }, { allowGuestWithoutAuth: true });
    if (!session.ok) throw failure(session.status);
    const page = window.location.pathname.slice(0, 500);
    const match = page.match(/^\/courses\/([^/]+)(?:\/lessons\/([^/]+))?\/?$/);
    let topic = "";
    try { topic = readDraft(localStorage.getItem(draftKey))?.topic ?? ""; } catch { /* Storage is optional. */ }
    topic = getMentorTopic() ?? topic;
    const context: { page: string; topic: string; path_id?: string; lesson_id?: string } = { page, topic };
    if (match) {
      context.path_id = decodeURIComponent(match[1]);
      if (match[2]) context.lesson_id = decodeURIComponent(match[2]);
    }
    const response = await secureFetch("/api/v1/mentor/messages", { ...options, method: "POST", headers, body: JSON.stringify({ question, context }) }, { allowGuestWithoutAuth: true });
    if (!response.ok) throw failure(response.status);
    const body: unknown = await json(response);
    if (!record(body) || typeof body.answer !== "string" || !body.answer.trim() || (body.kind !== "learning" && body.kind !== "redirect")) {
      throw new MentorError("Наставник прислал непонятный ответ. Попробуй ещё раз.");
    }
    return body.answer;
  } catch (error) {
    if (error instanceof MentorError) throw error;
    throw new MentorError("Не удалось связаться с наставником. Проверь соединение и попробуй снова.");
  }
}
