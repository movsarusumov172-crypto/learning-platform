import { api, invalidResponse, isRecord } from "./http";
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
  if (!isRecord(value) || typeof value.id !== "string" || !Array.isArray(value.stages)) {
    throw invalidResponse("курс");
  }
  return value as LearningPath;
}

/** Starts a guest session unless one (or an account) already exists. */
export async function ensureLearner(): Promise<void> {
  await api("/guest-session", { method: "POST" });
}

export async function getDirections(): Promise<Direction[]> {
  const payload = await api<unknown>("/directions");
  if (!isRecord(payload) || !Array.isArray(payload.directions)) {
    throw invalidResponse("список направлений");
  }
  return payload.directions as Direction[];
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
    learning_goal: request.goal,
  };
  return checkedPath(await api<unknown>("/learning-paths", { method: "POST", body }));
}

export async function startLesson(pathId: string, lessonId: string): Promise<PublicLesson> {
  const path = `/learning-paths/${encodeURIComponent(pathId)}/lessons/`;
  const lesson = await api<unknown>(`${path}${encodeURIComponent(lessonId)}/start`, {
    method: "POST",
  });
  if (!isRecord(lesson) || !Array.isArray(lesson.blocks)) throw invalidResponse("урок");
  return lesson as PublicLesson;
}

export function submitLesson(
  lessonId: string,
  answers: { block_id: string; value: AnswerValue }[],
): Promise<SubmissionResult> {
  return api(`/lessons/${encodeURIComponent(lessonId)}/submissions`, {
    method: "POST",
    body: { answers },
  });
}

export function getGamification(): Promise<Gamification> {
  return api("/gamification");
}

export function getHistory(): Promise<HistoryItem[]> {
  return api("/history");
}

export async function getMentorMessages(pathId: string | null): Promise<MentorMessage[]> {
  const query = pathId ? `?path_id=${encodeURIComponent(pathId)}` : "";
  const payload = await api<unknown>(`/mentor/messages${query}`);
  if (!isRecord(payload) || !Array.isArray(payload.messages)) {
    throw invalidResponse("переписку с наставником");
  }
  return payload.messages as MentorMessage[];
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

export function getPreferences(): Promise<Preferences> {
  return api("/preferences");
}

export function savePreferences(preferences: Preferences): Promise<Preferences> {
  return api("/preferences", { method: "PUT", body: preferences });
}
