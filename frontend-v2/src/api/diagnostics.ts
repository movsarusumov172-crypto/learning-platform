import { api, invalidResponse, isRecord } from "./http.ts";
import {
  checked, isDiagnosticResult, isDiagnosticState, isPublicLesson,
} from "./validation.ts";
import type { AnswerValue, PublicLesson } from "./types";

export type DiagnosticLevel = "easy" | "normal" | "hard";
export type LevelChoice = "beginner" | "easy" | "normal" | "stay";
export type DiagnosticValue = AnswerValue | { unknown: true };
export type DiagnosticState = {
  status: "not_required" | "ready" | "in_progress" | "decision_required" | "completed";
  level: DiagnosticLevel | null;
  completed_lessons: number;
  lesson_access: boolean;
  warning: string | null;
  allowed_levels: LevelChoice[];
  decision_lesson_id: string | null;
};
export type DiagnosticResult = {
  lesson_id: string;
  lesson_number: number;
  status: "in_progress" | "completed";
  results: { block_id: string; is_correct: boolean }[];
  incorrect_count: number;
  warning: string | null;
};

function diagnosticUrl(pathId: string): string {
  return `/learning-paths/${encodeURIComponent(pathId)}/diagnostics`;
}

export async function getDiagnosticState(pathId: string): Promise<DiagnosticState> {
  const state = await api<unknown>(`${diagnosticUrl(pathId)}/state`);
  return checked(state, isDiagnosticState, "состояние проверки знаний");
}

export async function startDiagnostic(
  pathId: string, level: DiagnosticLevel,
): Promise<PublicLesson> {
  const lesson = await api<unknown>(diagnosticUrl(pathId), { method: "POST", body: { level } });
  return checked(lesson, isPublicLesson, "проверку знаний");
}

export async function submitDiagnostic(request: {
  pathId: string;
  lessonId: string;
  answers: { block_id: string; value: DiagnosticValue }[];
}): Promise<DiagnosticResult> {
  const lessonUrl = `${diagnosticUrl(request.pathId)}/${encodeURIComponent(request.lessonId)}`;
  const url = `${lessonUrl}/submissions`;
  const result = await api<unknown>(url, {
    method: "POST",
    body: { answers: request.answers },
  });
  return checked(result, isDiagnosticResult, "результат проверки знаний");
}

export async function completeDiagnostic(
  pathId: string, lessonId: string,
): Promise<DiagnosticResult> {
  const url = `${diagnosticUrl(pathId)}/${encodeURIComponent(lessonId)}/complete`;
  const result = await api<unknown>(url, {
    method: "POST",
  });
  return checked(result, isDiagnosticResult, "результат завершения проверки");
}

export async function chooseDiagnosticLevel(request: {
  pathId: string;
  lessonId: string;
  level: LevelChoice;
}): Promise<{ selected_level: LevelChoice; path_id: string | null }> {
  const result = await api<unknown>(
    `${diagnosticUrl(request.pathId)}/${encodeURIComponent(request.lessonId)}/level-choice`, {
    method: "POST",
    body: { level: request.level },
  });
  if (!isRecord(result) || result.selected_level !== request.level ||
      (result.path_id !== null && typeof result.path_id !== "string")) {
    throw invalidResponse("выбор уровня");
  }
  return { selected_level: request.level, path_id: result.path_id };
}
