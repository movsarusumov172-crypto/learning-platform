import { request, type BlockResult } from "@/lib/learning-api";

export type ExerciseContext = { pathId: string; lessonId: string; diagnostic?: boolean };
export type WorkspaceState = {
  widget: { kind: "python"; starter_code: string; stdin: string };
  answer: { text: string } | null;
  result: BlockResult | null;
};

function endpoint(context: ExerciseContext, blockId: string): string {
  const kind = context.diagnostic ? "diagnostics" : "lessons";
  return `/api/v1/learning-paths/${encodeURIComponent(context.pathId)}/${kind}/` +
    `${encodeURIComponent(context.lessonId)}/blocks/${encodeURIComponent(blockId)}`;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object";
}

function isResult(value: unknown): value is BlockResult {
  return isRecord(value) && typeof value.block_id === "string" &&
    typeof value.is_correct === "boolean" && typeof value.feedback === "string" &&
    (value.hint === null || typeof value.hint === "string");
}

export async function getWorkspace(
  context: ExerciseContext, blockId: string, signal: AbortSignal,
): Promise<WorkspaceState> {
  const value = await request(`${endpoint(context, blockId)}/workspace`, signal);
  if (!isRecord(value) || !isRecord(value.widget) || value.widget.kind !== "python" ||
    typeof value.widget.starter_code !== "string" || typeof value.widget.stdin !== "string" ||
    !(value.answer === null || (isRecord(value.answer) && typeof value.answer.text === "string")) ||
    !(value.result === null || (isResult(value.result) && value.result.block_id === blockId))) {
    throw new Error("Сервис вернул неверную конфигурацию редактора Python.");
  }
  return value as WorkspaceState;
}

export async function checkExercise(
  context: ExerciseContext, blockId: string, text: string, signal: AbortSignal,
): Promise<BlockResult> {
  const result = await request(`${endpoint(context, blockId)}/submissions`, signal, {
    method: "POST", body: { value: { text } }, timeoutMs: 120_000,
  });
  if (!isResult(result) || result.block_id !== blockId) {
    throw new Error("Не удалось прочитать результат проверки задания.");
  }
  return result;
}
