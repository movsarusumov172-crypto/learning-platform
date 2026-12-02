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
  workspace_unavailable: "Не удалось подготовить редактор. Попробуй загрузить его ещё раз.",
  workspace_busy: "Сервис готовит другие задания. Через несколько секунд повтори загрузку.",
  workspace_not_supported: "Для этого задания редактор Python недоступен.",
  generation_unavailable:
    "Курс по этой теме пока недоступен. Выбери готовое направление из каталога или попробуй позже.",
  assessment_unavailable:
    "Проверка ответов временно недоступна. Ответы остались в форме.",
  diagnostic_unavailable:
    "AI-проверка знаний временно недоступна. Ответы остались в форме; попробуй позже.",
  guest_session_required:
    "Гостевая сессия закончилась. Создай новый маршрут, чтобы продолжить.",
  path_not_found: "Курс не найден в этой гостевой сессии.",
  lesson_not_found: "Урок не найден.",
  lesson_completed: "Этот урок уже пройден.",
  lesson_locked: "Сначала пройди предыдущий урок.",
  lesson_not_started: "Сначала открой урок.",
  lesson_generating: "Урок ещё готовится. Откроем его автоматически через несколько секунд.",
  diagnostic_required: "Сначала заверши обязательную проверку знаний.",
  diagnostic_choice_required: "Выбери, как продолжить проверку знаний.",
  diagnostic_completed: "Эта проверка уже завершена.",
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

export function isLessonBlock(value: unknown): value is LessonBlock {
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
    case "widget":
      return (
        typeof content.title === "string" &&
        typeof content.description === "string" &&
        typeof content.html === "string" &&
        Number.isFinite(content.height)
      );
    default:
      return false;
  }
}

export async function request(
  url: string,
  signal: AbortSignal,
  options?: { method: "POST"; body?: object; timeoutMs?: number },
): Promise<unknown> {
  const init: RequestInit = {
    method: options?.method,
    headers: options?.body ? { "Content-Type": "application/json" } : undefined,
    body: options?.body ? JSON.stringify(options.body) : undefined,
    signal: AbortSignal.any([signal, AbortSignal.timeout(options?.timeoutMs ?? 90_000)]),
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
      diagnostic_level: draft.diagnosticLevel === "start_from_zero" ? null : draft.diagnosticLevel || null,
      learning_goal: draft.goal.trim() || `Изучить ${draft.topic.trim()}`,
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

export type DiagnosticLevel = "easy" | "normal" | "hard";
export type DiagnosticChoiceLevel = DiagnosticLevel | "beginner" | "stay";
export type DiagnosticState = {
  status: "not_required" | "ready" | "in_progress" | "decision_required" | "completed";
  level: DiagnosticLevel | null;
  completed_lessons: number;
  lesson_access: boolean;
  warning: string | null;
  suggest_lower_level: boolean;
  allowed_levels: DiagnosticChoiceLevel[];
  decision_lesson_id: string | null;
};
export type DiagnosticResult = {
  lesson_id: string;
  level: DiagnosticLevel;
  lesson_number: number;
  incorrect_count: number;
  results: { block_id: string; is_correct: boolean }[];
  warning: string | null;
  suggest_lower_level: boolean;
  allowed_levels: DiagnosticChoiceLevel[];
};

const diagnosticLevels = ["easy", "normal", "hard"] as const;
const diagnosticChoices = ["easy", "normal", "hard", "beginner", "stay"] as const;

function parseDiagnosticResult(data: unknown, lessonId: string): DiagnosticResult {
  if (!isRecord(data) || data.lesson_id !== lessonId || !diagnosticLevels.includes(data.level as DiagnosticLevel) ||
    !isCount(data.lesson_number) || !isCount(data.incorrect_count) || data.incorrect_count > 7 ||
    !Array.isArray(data.results) || data.results.length !== 7 ||
    !data.results.every((item: unknown) => isRecord(item) && typeof item.block_id === "string" && typeof item.is_correct === "boolean") ||
    !(data.warning === null || typeof data.warning === "string") || typeof data.suggest_lower_level !== "boolean" ||
    !Array.isArray(data.allowed_levels) || !data.allowed_levels.every((item: unknown) => diagnosticChoices.includes(item as DiagnosticChoiceLevel)))
    throw new Error("Сервис вернул результат в неожиданном формате.");
  return data as DiagnosticResult;
}

export async function getDiagnosticState(pathId: string, signal: AbortSignal): Promise<DiagnosticState> {
  const data = await request(`${paths}/${encodeURIComponent(pathId)}/diagnostics/state`, signal);
  if (!isRecord(data) || !["not_required", "ready", "in_progress", "decision_required", "completed"].includes(String(data.status)) ||
    !(data.level === null || diagnosticLevels.includes(data.level as DiagnosticLevel)) ||
    !isCount(data.completed_lessons) || data.completed_lessons > 3 || typeof data.lesson_access !== "boolean" ||
    !(data.warning === null || typeof data.warning === "string") || typeof data.suggest_lower_level !== "boolean" ||
    !(data.decision_lesson_id === null || typeof data.decision_lesson_id === "string") ||
    !Array.isArray(data.allowed_levels) || !data.allowed_levels.every((item: unknown) => diagnosticChoices.includes(item as DiagnosticChoiceLevel)))
    throw new Error("Сервис вернул состояние диагностики в неожиданном формате.");
  return data as DiagnosticState;
}

export async function startDiagnostic(pathId: string, level: DiagnosticLevel, signal: AbortSignal): Promise<PublicLesson> {
  const data = await request(`${paths}/${encodeURIComponent(pathId)}/diagnostics`, signal, { method: "POST", body: { level } });
  if (!hasTitleAndId(data) || data.contract_version !== "1.0" || data.path_id !== pathId ||
    !publicLessonStatuses.has(String(data.status)) || !Array.isArray(data.blocks) ||
    data.blocks.length !== 7 || !data.blocks.every(isLessonBlock) ||
    !data.blocks.every((block: LessonBlock) => ["multiple_choice", "text_input", "practice"].includes(block.type)))
    throw new Error("Сервис вернул проверку в неожиданном формате.");
  return data as PublicLesson;
}

export async function submitDiagnostic(pathId: string, lessonId: string, answers: LessonAnswer[], signal: AbortSignal): Promise<DiagnosticResult> {
  const data = await request(`${paths}/${encodeURIComponent(pathId)}/diagnostics/${encodeURIComponent(lessonId)}/submissions`, signal, { method: "POST", body: { answers }, timeoutMs: 180_000 });
  return parseDiagnosticResult(data, lessonId);
}

export async function completeDiagnostic(pathId: string, lessonId: string, signal: AbortSignal): Promise<DiagnosticResult> {
  const data = await request(`${paths}/${encodeURIComponent(pathId)}/diagnostics/${encodeURIComponent(lessonId)}/complete`, signal, { method: "POST", body: {}, timeoutMs: 180_000 });
  return parseDiagnosticResult(data, lessonId);
}

export async function chooseDiagnosticLevel(pathId: string, lessonId: string, level: DiagnosticChoiceLevel, signal: AbortSignal): Promise<{ selected_level: string; path_id: string | null }> {
  const data = await request(`${paths}/${encodeURIComponent(pathId)}/diagnostics/${encodeURIComponent(lessonId)}/level-choice`, signal, { method: "POST", body: { level } });
  if (!isRecord(data) || data.selected_level !== level || !(data.path_id === null || typeof data.path_id === "string") || (level !== "stay" && !data.path_id) || (level === "stay" && data.path_id !== null))
    throw new Error("Сервис не подтвердил выбранный уровень.");
  return data as { selected_level: string; path_id: string | null };
}

export type CourseStatistics = {
  completed_lessons: number; total_lessons: number; remaining_lessons: number;
  correct_answers: number; incorrect_answers: number; success_percent: number | null;
  errors: { attempt_id: string; block_id: string; lesson_title: string; occurred_at: string; feedback: string; hint: string | null }[];
};

export async function getCourseStatistics(pathId: string, signal: AbortSignal): Promise<CourseStatistics> {
  const data = await request(`${paths}/${encodeURIComponent(pathId)}/statistics`, signal);
  if (!isRecord(data) || !isCount(data.completed_lessons) || !isCount(data.total_lessons) ||
    !isCount(data.remaining_lessons) || !isCount(data.correct_answers) || !isCount(data.incorrect_answers) ||
    !(data.success_percent === null || typeof data.success_percent === "number") || !Array.isArray(data.errors) ||
    !data.errors.every((item: unknown) => isRecord(item) && typeof item.attempt_id === "string" && typeof item.block_id === "string" && typeof item.lesson_title === "string" && typeof item.occurred_at === "string" && typeof item.feedback === "string" && (item.hint === null || typeof item.hint === "string")))
    throw new Error("Сервис вернул статистику в неожиданном формате.");
  return data as CourseStatistics;
}
