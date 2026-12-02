import { Puzzle } from "lucide-react";
import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import type { AnswerValue, BlockResult, LessonBlock } from "../api/types";
import type { ExerciseAddress } from "../api/workspaces";
import { PythonExercise } from "./PythonExercise";

export const ANSWERABLE = new Set<LessonBlock["type"]>([
  "multiple_choice",
  "text_input",
  "practice",
]);

type BlockProps = {
  block: LessonBlock;
  value: AnswerValue | undefined;
  result: BlockResult | undefined;
  disabled: boolean;
  onAnswer: (value: AnswerValue) => void;
  address?: ExerciseAddress;
};

function Feedback({ result }: { result: BlockResult | undefined }) {
  if (!result) return null;
  return (
    <div className="feedback" role="status">
      {result.is_correct ? "Верно." : result.feedback}
      {result.hint && <small> Подсказка: {result.hint}</small>}
    </div>
  );
}

function textOf(value: AnswerValue | undefined): string {
  return value && "text" in value ? value.text : "";
}

/** One lesson block from the server; markup in theory is rendered as text, never executed. */
export function LessonBlockView({ block, value, result, disabled, onAnswer, address }: BlockProps) {
  if (block.type === "practice" && block.content.language === "python" && address) {
    return (
      <>
        <PythonExercise
          address={address}
          prompt={block.content.prompt}
          value={value}
          disabled={disabled}
          onAnswer={onAnswer}
        />
        <Feedback result={result} />
      </>
    );
  }
  switch (block.type) {
    case "theory":
      return (
        <div className="markdown">
          <ReactMarkdown remarkPlugins={[remarkMath, remarkGfm]} rehypePlugins={[rehypeKatex]}>
            {block.content.body}
          </ReactMarkdown>
        </div>
      );
    case "code":
      return (
        <div className="markdown">
          <pre>
            <code>{block.content.code}</code>
          </pre>
        </div>
      );
    case "multiple_choice":
      return (
        <fieldset className="choices" disabled={disabled}>
          <legend>{block.content.prompt}</legend>
          {block.content.options.map((option) => (
            <label key={option.id}>
              <input
                type="radio"
                name={block.id}
                checked={!!value && "option_id" in value && value.option_id === option.id}
                onChange={() => onAnswer({ option_id: option.id })}
              />
              {option.text}
            </label>
          ))}
          <Feedback result={result} />
        </fieldset>
      );
    case "text_input":
    case "practice":
      return (
        <div className="exercise">
          <p>{block.content.prompt}</p>
          {block.type === "practice" && block.content.instructions && (
            <small>{block.content.instructions}</small>
          )}
          <textarea
            aria-label={block.content.prompt}
            value={textOf(value)}
            disabled={disabled}
            placeholder={
              block.type === "text_input" ? block.content.placeholder : "Напиши свой ответ"
            }
            onChange={(event) => onAnswer({ text: event.target.value })}
          />
          <Feedback result={result} />
        </div>
      );
    case "widget":
      return (
        <div className="feedback">
          <Puzzle size={18} aria-hidden="true" /> Интерактивный пример «{block.content.title}» пока
          открывается только в основной версии сайта.
        </div>
      );
    default:
      return <div className="feedback">Этот формат блока пока не поддерживается.</div>;
  }
}
