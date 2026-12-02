import { api, invalidResponse, isRecord } from "./http.ts";
import {
  checked, isGamification, isHistory, isLearningPath, isMentorHistory, isPreferences,
  isPublicLesson, isSubmission,
} from "./validation.ts";
import type {
  AnswerValue,
  Direction,
  Gamification,
  HistoryItem,
  LearningPath,
  Level,
  MentorMessage,
  Preferences,
  PublicLesson,
  SubmissionResult,
} from "./types";

function checkedPath(value: unknown): LearningPath {
  return checked(value, isLearningPath, "курс");
}

/** Starts a guest session unless one (or an account) already exists. */
let guestRequest: Promise<unknown> | null = null;

export async function ensureLearner(): Promise<void> {
  // A pair of first requests could otherwise create two guests and overwrite the cookie.
  if (!guestRequest) guestRequest = api("/guest-session", { method: "POST" });
  try {
    await guestRequest;
  } finally {
    guestRequest = null;
  }
}

export async function getDirections(): Promise<Direction[]> {
  const payload = await api<unknown>("/directions");
  if (!isRecord(payload) || !Array.isArray(payload.directions)) {
    throw invalidResponse("список направлений");
  }
  return payload.directions.map((direction) => {
    if (!isRecord(direction) || typeof direction.id !== "string" ||
        typeof direction.title !== "string") throw invalidResponse("направление");
    return { id: direction.id, title: direction.title };
  });
}

export async function listPaths(): Promise<LearningPath[]> {
  const payload = await api<unknown>("/learning-paths");
  if (!Array.isArray(payload)) throw invalidResponse("список курсов");
  return payload.map(checkedPath);
}

export async function getPath(pathId: string): Promise<LearningPath> {
  return checkedPath(await api<unknown>(`/learning-paths/${encodeURIComponent(pathId)}`));
}

export type NewPath = {
  directionId: string | null;
  topic: string;
  level: Level;
  goal: string;
};

export async function createPath(request: NewPath): Promise<LearningPath> {
  const body = {
    direction_id: request.directionId,
    custom_topic: request.directionId ? null : request.topic,
    current_level: request.level,
    diagnostic_level: diagnosticLevel(request.level),
    learning_goal: request.goal,
  };
  return checkedPath(await api<unknown>("/learning-paths", { method: "POST", body }));
}

function diagnosticLevel(level: Level): "normal" | "hard" | null {
  if (level === "intermediate") return "normal";
  if (level === "advanced") return "hard";
  return null;
}

export async function startLesson(pathId: string, lessonId: string): Promise<PublicLesson> {
  const path = `/learning-paths/${encodeURIComponent(pathId)}/lessons/`;
  const lesson = await api<unknown>(`${path}${encodeURIComponent(lessonId)}/start`, {
    method: "POST",
  });
  return checked(lesson, isPublicLesson, "урок");
}

export async function submitLesson(
  lessonId: string,
  answers: { block_id: string; value: AnswerValue }[],
): Promise<SubmissionResult> {
  const result = await api<unknown>(`/lessons/${encodeURIComponent(lessonId)}/submissions`, {
    method: "POST",
    body: { answers },
  });
  return checked(result, isSubmission, "результат проверки");
}

export async function getGamification(): Promise<Gamification> {
  return checked(await api<unknown>("/gamification"), isGamification, "прогресс");
}

export async function getHistory(): Promise<HistoryItem[]> {
  return checked(await api<unknown>("/history"), isHistory, "историю занятий");
}

export async function getMentorMessages(pathId: string | null): Promise<MentorMessage[]> {
  const query = pathId ? `?path_id=${encodeURIComponent(pathId)}` : "";
  const payload = await api<unknown>(`/mentor/messages${query}`);
  if (!isRecord(payload) || !Array.isArray(payload.messages)) {
    throw invalidResponse("переписку с наставником");
  }
  return checked(payload.messages, isMentorHistory, "переписку с наставником");
}

export async function askMentor(question: string, path: LearningPath | null): Promise<string> {
  const context = path
    ? { page: "mentor", topic: path.topic, path_id: path.id }
    : { page: "mentor", topic: "" };
  const reply = await api<unknown>("/mentor/messages", {
    method: "POST",
    body: { question, context },
  });
  if (!isRecord(reply) || typeof reply.answer !== "string") {
    throw invalidResponse("ответ наставника");
  }
  return reply.answer;
}

export async function getPreferences(): Promise<Preferences> {
  return checked(await api<unknown>("/preferences"), isPreferences, "настройки");
}

export async function savePreferences(preferences: Preferences): Promise<Preferences> {
  const saved = await api<unknown>("/preferences", { method: "PUT", body: preferences });
  return checked(saved, isPreferences, "настройки");
}
