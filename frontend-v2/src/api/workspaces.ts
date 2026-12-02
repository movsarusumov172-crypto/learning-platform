import { api } from "./http.ts";
import type { BlockResult } from "./types";
import { checked, isBlockResult, isWorkspace } from "./validation.ts";

export type ExerciseAddress = {
  pathId: string;
  lessonId: string;
  blockId: string;
  diagnostic?: boolean;
};
export type Workspace = {
  widget: { kind: "python"; starter_code: string; stdin: string };
  answer: { text: string } | null;
  result: BlockResult | null;
};

function exerciseUrl(address: ExerciseAddress): string {
  const section = address.diagnostic ? "diagnostics" : "lessons";
  return `/learning-paths/${encodeURIComponent(address.pathId)}/${section}/` +
    `${encodeURIComponent(address.lessonId)}/blocks/${encodeURIComponent(address.blockId)}`;
}

export async function getWorkspace(address: ExerciseAddress): Promise<Workspace> {
  return checked(await api<unknown>(`${exerciseUrl(address)}/workspace`), isWorkspace, "редактор");
}

export async function checkExercise(address: ExerciseAddress, text: string): Promise<BlockResult> {
  const result = await api<unknown>(`${exerciseUrl(address)}/submissions`, {
    method: "POST", body: { value: { text } },
  });
  return checked(result, isBlockResult, "результат проверки задания");
}
