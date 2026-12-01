import { secureFetch, ApiFailure } from "./auth-api";
import type { LessonAnswer, LessonBlock, PublicLesson } from "./lesson-content";
import type { LearningDraft } from "./onboarding";

type PathStatus = "generating" | "active" | "failed" | "completed";
type LessonStatus = "locked" | "available" | "in_progress" | "completed";

export type CourseLesson = { id: string; title: string; status: LessonStatus };
export type LearningPath = {
  id: string;
  title: string;
  status: PathStatus;
  stages: { id: string; title: string; lessons: CourseLesson[] }[];
};
export type Direction = {
  id: string;
  title: string;
  specializations: { id: string; title: string }[];
};
export type Progress = { completed_lessons: number; total_lessons: number };
export type BlockResult = {
  block_id: string;
  is_correct: boolean;
  feedback: string;
  hint: string | null;
};
export type SubmissionResult = {
  lesson_id: string;
  status: "submitted" | "completed";
  score: { value: number; maximum: number };
  feedback: string;
  results: BlockResult[];
  progress: Progress;
};

const errorMessages: Record<string, string> = {
  generation_unavailable:
    "Курс по этой теме пока недоступен. Выбери готовое направление из каталога или попробуй позже.",
  assessment_unavailable:
    "Проверка ответов временно недоступна. Ответы остались в форме.",
  guest_session_required:
    "Гостевая сессия закончилась. Создай новый маршрут, чтобы продолжить.",
  path_not_found: "Курс не найден в этой гостевой сессии.",
  lesson_not_found: "Урок не найден.",
  lesson_completed: "Этот урок уже пройден.",
  lesson_locked: "Сначала пройди предыдущий урок.",
  lesson_not_started: "Сначала открой урок.",
  invalid_answers:
    "Сервис не смог принять ответы. Проверь их и попробуй снова.",
  incomplete_submission: "Ответь на все задания перед проверкой.",
  direction_not_found: "Направление больше недоступно. Выбери тему заново.",
  origin_not_allowed: "Сервис обучения не разрешил запрос с этого адреса.",
};

export class LearningApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}

const paths = "/api/v1/learning-paths";
const pathStatuses = new Set(["generating", "active", "failed", "completed"]);
const lessonStatuses = new Set([
  "locked",
  "available",
  "in_progress",
  "completed",
]);
const publicLessonStatuses = new Set([
  "not_started",
  "in_progress",
  "submitted",
  "completed",
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function hasTitleAndId(
  value: unknown,
): value is Record<string, unknown> & { id: string; title: string } {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    value.id.length > 0 &&
    typeof value.title === "string"
  );
}

function isCourseLesson(value: unknown): value is CourseLesson {
  return (
    hasTitleAndId(value) &&
    typeof value.status === "string" &&
    lessonStatuses.has(value.status)
  );
}

function isLearningPath(value: unknown): value is LearningPath {
  return (
    hasTitleAndId(value) &&
    typeof value.status === "string" &&
    pathStatuses.has(value.status) &&
    Array.isArray(value.stages) &&
    value.stages.every(
      (stage: unknown) =>
        hasTitleAndId(stage) &&
        Array.isArray(stage.lessons) &&
        stage.lessons.every(isCourseLesson),
    )
  );
}

function isLessonBlock(value: unknown): value is LessonBlock {
  if (
    !isRecord(value) ||
    typeof value.id !== "string" ||
    !isRecord(value.content)
  )
    return false;
  const { content } = value;
  switch (value.type) {
    case "theory":
      return content.format === "markdown" && typeof content.body === "string";
    case "code":
      return (
        typeof content.language === "string" && typeof content.code === "string"
      );
    case "multiple_choice":
      return (
        typeof content.prompt === "string" &&
        Array.isArray(content.options) &&
        content.options.every(
          (option: unknown) =>
            isRecord(option) &&
            typeof option.id === "string" &&
            typeof option.text === "string",
        )
      );
    case "text_input":
      return (
        typeof content.prompt === "string" &&
        (content.placeholder === undefined ||
          typeof content.placeholder === "string") &&
        (content.multiline === undefined ||
          typeof content.multiline === "boolean")
      );
    case "practice":
      return (
        typeof content.prompt === "string" &&
        (content.language === undefined ||
          typeof content.language === "string") &&
        (content.instructions === undefined ||
          typeof content.instructions === "string")
      );
    default:
      return false;
  }
}

async function request(
  url: string,
  signal: AbortSignal,
  options?: { method: "POST"; body?: object },
): Promise<unknown> {
  const init: RequestInit = {
    method: options?.method,
    headers: options?.body ? { "Content-Type": "application/json" } : undefined,
    body: options?.body ? JSON.stringify(options.body) : undefined,
    signal: AbortSignal.any([signal, AbortSignal.timeout(90_000)]),
    cache: "no-store",
    credentials: "include",
  };
  let response: Response;
  try {
    response = options?.method ? await secureFetch(url, init, { allowGuestWithoutAuth: true }) : await fetch(url, init);
  } catch (error) {
    if (error instanceof ApiFailure) throw new LearningApiError(error.code, error.message);
    throw error;
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => undefined);
    const code =
      isRecord(body) &&
      isRecord(body.error) &&
      typeof body.error.code === "string"
        ? body.error.code
        : "http_error";
    if (Object.hasOwn(errorMessages, code))
      throw new LearningApiError(code, errorMessages[code]);
    if (response.status === 409) {
      throw new LearningApiError(code, "Состояние урока изменилось. Обнови страницу и попробуй снова.");
    }
    if (response.status === 422) {
      throw new LearningApiError(code, "Не удалось принять ответы. Проверь заполнение заданий и попробуй снова.");
    }
    if (response.status === 429) {
      throw new LearningApiError(code, "Сервис проверки сейчас занят. Ответы сохранены в форме; попробуй ещё раз позже.");
    }
    if (
      response.status === 404 ||
      response.status === 502 ||
      response.status === 503
    ) {
      throw new LearningApiError(
        code,
        "Сервис обучения сейчас недоступен. Попробуй позже.",
      );
    }
    throw new LearningApiError(
      code,
      "Сервис не смог выполнить запрос. Попробуй ещё раз.",
    );
  }
  try {
    return await response.json();
  } catch {
    throw new Error("Сервис вернул ответ в неожиданном формате.");
  }
}

export async function createLearningPath(
  draft: LearningDraft & { level: Exclude<LearningDraft["level"], ""> },
  signal: AbortSignal,
) {
  const response = await request(paths, signal, {
    method: "POST",
    body: {
      direction_id: draft.source?.directionId ?? null,
      specialization_id: draft.source?.specializationId ?? null,
      custom_topic: draft.source ? null : draft.topic,
      current_level: draft.level,
      learning_goal: draft.goal,
    },
  });
  if (!isLearningPath(response))
    throw new Error("Не удалось прочитать программу обучения.");
  return response;
}

export async function getDirections(signal: AbortSignal): Promise<Direction[]> {
  const data = await request("/api/v1/directions", signal);
  if (
    !isRecord(data) ||
    !Array.isArray(data.directions) ||
    !data.directions.every(
      (entry: unknown) =>
        hasTitleAndId(entry) &&
        Array.isArray(entry.specializations) &&
        entry.specializations.every(hasTitleAndId),
    )
  )
    throw new Error("Не удалось прочитать каталог направлений.");
  return data.directions;
}

function isCount(value: unknown): value is number {
  return typeof value === "number" && Number.isInteger(value) && value >= 0;
}

function isProgress(value: unknown): value is Progress {
  return (
    isRecord(value) &&
    isCount(value.completed_lessons) &&
    isCount(value.total_lessons) &&
    value.completed_lessons <= value.total_lessons
  );
}

function isBlockResult(value: unknown): value is BlockResult {
  return (
    isRecord(value) &&
    typeof value.block_id === "string" &&
    typeof value.is_correct === "boolean" &&
    typeof value.feedback === "string" &&
    (value.hint === null || typeof value.hint === "string")
  );
}

export async function getCourseProgress(
  id: string,
  signal: AbortSignal,
): Promise<Progress> {
  const data = await request(
    `${paths}/${encodeURIComponent(id)}/progress`,
    signal,
  );
  if (!isProgress(data))
    throw new Error("Не удалось прочитать прогресс курса.");
  return data;
}

export async function submitLessonAnswers(
  id: string,
  answers: LessonAnswer[],
  signal: AbortSignal,
): Promise<SubmissionResult> {
  const data = await request(
    `/api/v1/lessons/${encodeURIComponent(id)}/submissions`,
    signal,
    {
      method: "POST",
      body: { answers },
    },
  );
  if (
    !isRecord(data) ||
    data.lesson_id !== id ||
    !["submitted", "completed"].includes(String(data.status)) ||
    !isRecord(data.score) ||
    !isCount(data.score.value) ||
    !isCount(data.score.maximum) ||
    data.score.value > data.score.maximum ||
    typeof data.feedback !== "string" ||
    !Array.isArray(data.results) ||
    !data.results.every(isBlockResult) ||
    !isProgress(data.progress)
  )
    throw new Error("Не удалось прочитать результат проверки.");
  return data as SubmissionResult;
}

export async function getLearningPath(id: string, signal: AbortSignal) {
  const response = await request(`${paths}/${encodeURIComponent(id)}`, signal);
  if (!isLearningPath(response) || response.id !== id)
    throw new Error("Не удалось прочитать программу обучения.");
  return response;
}

export async function startCourseLesson(
  pathId: string,
  lessonId: string,
  signal: AbortSignal,
): Promise<PublicLesson> {
  const response = await request(
    `${paths}/${encodeURIComponent(pathId)}/lessons/${encodeURIComponent(lessonId)}/start`,
    signal,
    { method: "POST" },
  );
  if (
    !hasTitleAndId(response) ||
    response.contract_version !== "1.0" ||
    response.id !== lessonId ||
    response.path_id !== pathId ||
    typeof response.status !== "string" ||
    !publicLessonStatuses.has(response.status) ||
    !Array.isArray(response.blocks) ||
    !response.blocks.every(isLessonBlock)
  )
    throw new Error("Не удалось прочитать материал урока.");
  return response as PublicLesson;
}

export function isReadyCourse(path: LearningPath) {
  return path.status === "active" || path.status === "completed";
}

export function firstAvailableLesson(path: LearningPath) {
  if (path.status !== "active") return undefined;
  for (const stage of path.stages) {
    const lesson = stage.lessons.find(
      ({ status }) => status === "available" || status === "in_progress",
    );
    if (lesson) return lesson;
  }
}
