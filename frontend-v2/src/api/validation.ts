import { invalidResponse, isRecord } from "./http.ts";
import type {
  Account, BlockResult, Gamification, HistoryItem, LearningPath, LessonBlock, MapLesson,
  MapStage, MentorMessage, Preferences, PublicLesson, SubmissionResult,
} from "./types";
import type { DiagnosticResult, DiagnosticState } from "./diagnostics";
import type { Workspace } from "./workspaces";

export function checked<T>(
  value: unknown,
  guard: (value: unknown) => value is T,
  description: string,
): T {
  if (!guard(value)) throw invalidResponse(description);
  return value;
}

function isMapLesson(value: unknown): value is MapLesson {
  return isRecord(value) && typeof value.id === "string" && typeof value.title === "string" &&
    typeof value.status === "string" &&
    ["locked", "available", "in_progress", "completed"].includes(value.status);
}

function isStage(value: unknown): value is MapStage {
  return isRecord(value) && typeof value.id === "string" && typeof value.title === "string" &&
    Array.isArray(value.lessons) && value.lessons.every(isMapLesson);
}

export function isLearningPath(value: unknown): value is LearningPath {
  return isRecord(value) && typeof value.id === "string" && typeof value.title === "string" &&
    typeof value.topic === "string" && typeof value.learning_goal === "string" &&
    typeof value.current_level === "string" && typeof value.status === "string" &&
    ["beginner", "intermediate", "advanced"].includes(value.current_level) &&
    ["generating", "active", "failed", "completed"].includes(value.status) &&
    Array.isArray(value.stages) && value.stages.every(isStage);
}

function optionalText(value: unknown): boolean {
  return value === undefined || typeof value === "string";
}

export function isLessonBlock(value: unknown): value is LessonBlock {
  if (!isRecord(value) || typeof value.id !== "string" || !isRecord(value.content)) return false;
  const content = value.content;
  switch (value.type) {
    case "theory":
      return content.format === "markdown" && typeof content.body === "string";
    case "code":
      return typeof content.language === "string" && typeof content.code === "string";
    case "multiple_choice":
      return typeof content.prompt === "string" && Array.isArray(content.options) &&
        content.options.every((option) => isRecord(option) &&
          typeof option.id === "string" && typeof option.text === "string");
    case "text_input":
      return typeof content.prompt === "string" && optionalText(content.placeholder) &&
        (content.multiline === undefined || typeof content.multiline === "boolean");
    case "practice":
      return typeof content.prompt === "string" && optionalText(content.instructions) &&
        optionalText(content.language);
    case "widget":
      return typeof content.title === "string";
    default:
      return false;
  }
}

export function isPublicLesson(value: unknown): value is PublicLesson {
  return isRecord(value) && typeof value.id === "string" && typeof value.path_id === "string" &&
    typeof value.title === "string" && Array.isArray(value.blocks) &&
    value.blocks.every(isLessonBlock) &&
    new Set(value.blocks.map((block) => block.id)).size === value.blocks.length;
}

function finiteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

export function isBlockResult(value: unknown): value is BlockResult {
  return isRecord(value) && typeof value.block_id === "string" &&
    typeof value.is_correct === "boolean" && typeof value.feedback === "string" &&
    (value.hint === null || typeof value.hint === "string");
}

export function isSubmission(value: unknown): value is SubmissionResult {
  return isRecord(value) && (value.status === "completed" || value.status === "submitted") &&
    isRecord(value.score) && finiteNumber(value.score.value) && finiteNumber(value.score.maximum) &&
    typeof value.feedback === "string" && Array.isArray(value.results) &&
    value.results.every(isBlockResult);
}

export function isAccount(value: unknown): value is Account {
  return isRecord(value) && typeof value.name === "string" && typeof value.email === "string";
}

export function isPreferences(value: unknown): value is Preferences {
  return isRecord(value) &&
    (value.display_name === null || typeof value.display_name === "string") &&
    typeof value.show_mentor === "boolean" && typeof value.reduce_motion === "boolean";
}

export function isGamification(value: unknown): value is Gamification {
  return isRecord(value) && finiteNumber(value.xp) && finiteNumber(value.level) &&
    finiteNumber(value.level_progress_percent) && finiteNumber(value.current_streak) &&
    finiteNumber(value.best_streak) && Array.isArray(value.achievements) &&
    value.achievements.every((item) => isRecord(item) &&
      typeof item.id === "string" && typeof item.title === "string");
}

export function isHistory(value: unknown): value is HistoryItem[] {
  return Array.isArray(value) && value.every((item) => isRecord(item) &&
    typeof item.path_id === "string" && typeof item.lesson_id === "string" &&
    typeof item.lesson_title === "string" && typeof item.course_title === "string" &&
    finiteNumber(item.completed_at));
}

export function isMentorHistory(value: unknown): value is MentorMessage[] {
  return Array.isArray(value) && value.every((item) => isRecord(item) &&
    (item.role === "learner" || item.role === "mentor") && typeof item.text === "string" &&
    finiteNumber(item.created_at));
}

export function isWorkspace(value: unknown): value is Workspace {
  return isRecord(value) && isRecord(value.widget) && value.widget.kind === "python" &&
    typeof value.widget.starter_code === "string" && typeof value.widget.stdin === "string" &&
    (value.answer === null || (isRecord(value.answer) && typeof value.answer.text === "string")) &&
    (value.result === null || isBlockResult(value.result));
}

function isDiagnosticBlockResult(value: unknown): boolean {
  return isRecord(value) && typeof value.block_id === "string" &&
    typeof value.is_correct === "boolean";
}

export function isDiagnosticResult(value: unknown): value is DiagnosticResult {
  return isRecord(value) && typeof value.lesson_id === "string" &&
    finiteNumber(value.lesson_number) && finiteNumber(value.incorrect_count) &&
    (value.status === "in_progress" || value.status === "completed") &&
    (value.warning === null || typeof value.warning === "string") && Array.isArray(value.results) &&
    value.results.every(isDiagnosticBlockResult);
}

export function isDiagnosticState(value: unknown): value is DiagnosticState {
  if (!isRecord(value) || typeof value.status !== "string") return false;
  const validStatus = [
    "not_required", "ready", "in_progress", "decision_required", "completed",
  ].includes(value.status);
  const validLevel = value.level === null || value.level === "easy" ||
    value.level === "normal" || value.level === "hard";
  return validStatus && validLevel && finiteNumber(value.completed_lessons) &&
    typeof value.lesson_access === "boolean" &&
    (value.warning === null || typeof value.warning === "string") &&
    (value.decision_lesson_id === null || typeof value.decision_lesson_id === "string") &&
    Array.isArray(value.allowed_levels) && value.allowed_levels.every((level) =>
      level === "beginner" || level === "easy" || level === "normal" || level === "stay");
}
