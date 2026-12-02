/**
 * Public types from docs/CONTENT_CONTRACT.md v1.0 plus the proposed v1.1 `widget` block.
 * No private assessment data.
 */
export type BlockContent = {
  theory: { format: "markdown"; body: string };
  code: { language: string; code: string };
  multiple_choice: { prompt: string; options: { id: string; text: string }[] };
  text_input: { prompt: string; placeholder?: string; multiline?: boolean };
  practice: { prompt: string; language?: string; instructions?: string };
  widget: { title: string; description: string; html: string; height: number };
};
export type BlockType = keyof BlockContent;
export type LessonBlock = {
  [K in BlockType]: { id: string; type: K; content: BlockContent[K] };
}[BlockType];
export type AnswerValue = { option_id: string } | { text: string } | { unknown: true };
export type LessonAnswer = { block_id: string; value: AnswerValue };
export type PublicLesson = {
  contract_version: "1.0";
  id: string;
  path_id: string;
  title: string;
  status: "not_started" | "in_progress" | "submitted" | "completed";
  blocks: LessonBlock[];
};
