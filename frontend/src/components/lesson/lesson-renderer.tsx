"use client";

import type { ComponentType } from "react";
import type { BlockResult } from "@/lib/learning-api";
import Markdown from "react-markdown";
import { Notice } from "@/components/ui";
import { PythonPractice } from "@/components/lesson/python-practice";
import { WidgetBlock } from "@/components/lesson/widget-block";
import type { ExerciseContext } from "@/lib/workspace-api";
import type {
  AnswerValue,
  BlockContent,
  BlockType,
  LessonBlock,
} from "@/lib/lesson-content";

type BlockProps<K extends BlockType> = {
  id: string;
  content: BlockContent[K];
  value?: AnswerValue;
  disabled?: boolean;
  onChange: (value: AnswerValue) => void;
  context?: ExerciseContext;
  onPassed?: (id: string) => void;
};
type BlockRegistry = { [K in BlockType]: ComponentType<BlockProps<K>> };

function TheoryBlock({ content }: BlockProps<"theory">) {
  // Raw HTML is disabled. Markdown handles only text; model output is never executable.
  return (
    <div className="lesson-prose">
      <Markdown skipHtml>{content.body}</Markdown>
    </div>
  );
}
function CodeBlock({ content }: BlockProps<"code">) {
  return (
    <div className="code-block">
      <div className="code-label">{content.language}</div>
      <pre>
        <code>{content.code}</code>
      </pre>
    </div>
  );
}
function MultipleChoiceBlock({
  id,
  content,
  value,
  disabled,
  onChange,
}: BlockProps<"multiple_choice">) {
  return (
    <fieldset className="lesson-question">
      <legend>{content.prompt}</legend>
      {content.options.map((option) => (
        <label className="answer-option" key={option.id}>
          <input
            type="radio"
            name={id}
            disabled={disabled}
            checked={
              !!value && "option_id" in value && value.option_id === option.id
            }
            onChange={() => onChange({ option_id: option.id })}
          />
          <span>{option.text}</span>
        </label>
      ))}
    </fieldset>
  );
}
function TextInputBlock({
  id,
  content,
  value,
  disabled,
  onChange,
}: BlockProps<"text_input">) {
  const shared = {
    id,
    className: "text-input",
    placeholder: content.placeholder ?? "",
    disabled,
    value: value && "text" in value ? value.text : "",
    onChange: (
      event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>,
    ) => onChange({ text: event.target.value }),
  };
  return (
    <div className="lesson-question">
      <label className="field-label" htmlFor={id}>
        {content.prompt}
      </label>
      {content.multiline ? (
        <textarea {...shared} rows={4} />
      ) : (
        <input {...shared} />
      )}
    </div>
  );
}
function PracticeBlock({
  id,
  content,
  value,
  disabled,
  onChange,
  context,
  onPassed,
}: BlockProps<"practice">) {
  if (content.language === "python" && context) {
    return <PythonPractice
      id={id}
      prompt={content.prompt}
      value={value}
      disabled={disabled}
      context={context}
      onChange={onChange}
      onPassed={onPassed}
    />;
  }
  return (
    <div className="lesson-question">
      <label className="field-label" htmlFor={id}>
        {content.prompt}
      </label>
      {content.instructions && (
        <p id={`${id}-instructions`} className="field-help">
          {content.instructions}
        </p>
      )}
      {content.language && (
        <span className="tiny-label">{content.language}</span>
      )}
      <textarea
        id={id}
        className="text-input practice-input"
        rows={6}
        disabled={disabled}
        aria-describedby={
          content.instructions ? `${id}-instructions` : undefined
        }
        spellCheck={false}
        value={value && "text" in value ? value.text : ""}
        onChange={(event) => onChange({ text: event.target.value })}
      />
    </div>
  );
}

export const blockRegistry: BlockRegistry = {
  theory: TheoryBlock,
  code: CodeBlock,
  multiple_choice: MultipleChoiceBlock,
  text_input: TextInputBlock,
  practice: PracticeBlock,
  widget: WidgetBlock,
};

function RegisteredBlock<K extends BlockType>({
  block,
  value,
  disabled,
  onChange,
  context,
  onPassed,
}: {
  block: { id: string; type: K; content: BlockContent[K] };
  value?: AnswerValue;
  disabled?: boolean;
  onChange: (value: AnswerValue) => void;
  context?: ExerciseContext;
  onPassed?: (id: string) => void;
}) {
  if (!Object.prototype.hasOwnProperty.call(blockRegistry, block.type))
    return (
      <Notice tone="error" title="Этот формат блока пока не поддерживается">
        Обнови страницу. Если ошибка повторится, сообщи команде.
      </Notice>
    );
  const Component = blockRegistry[block.type] as ComponentType<BlockProps<K>>;
  return (
    <Component
      id={block.id}
      content={block.content}
      value={value}
      disabled={disabled}
      onChange={onChange}
      context={context}
      onPassed={onPassed}
    />
  );
}

export function LessonRenderer({
  blocks,
  answers,
  feedback,
  disabled,
  allowUnknown = false,
  onAnswer,
  context,
  onPracticePassed,
}: {
  blocks: LessonBlock[];
  answers: Record<string, AnswerValue>;
  feedback?: BlockResult[];
  disabled?: boolean;
  allowUnknown?: boolean;
  onAnswer: (blockId: string, value: AnswerValue) => void;
  context?: ExerciseContext;
  onPracticePassed?: (id: string) => void;
}) {
  if (!blocks.length)
    return (
      <Notice title="В уроке пока нет материала">
        Попробуй открыть его позже.
      </Notice>
    );
  return (
    <div className="lesson-blocks">
      {blocks.map((block) => {
        const evaluation = feedback?.find(
          ({ block_id }) => block_id === block.id,
        );
        return (
          <section
            className="lesson-block"
            id={`lesson-block-${block.id}`}
            key={block.id}
            tabIndex={-1}
          >
            <RegisteredBlock
              block={block}
              value={answers[block.id]}
              disabled={disabled}
              onChange={(value) => onAnswer(block.id, value)}
              context={context}
              onPassed={onPracticePassed}
            />
            {allowUnknown && (
              <button
                type="button"
                className={`lesson-unknown${answers[block.id] && "unknown" in answers[block.id] ? " selected" : ""}`}
                disabled={disabled}
                aria-pressed={Boolean(answers[block.id] && "unknown" in answers[block.id])}
                onClick={() => onAnswer(block.id, { unknown: true })}
              >
                Не знаю
              </button>
            )}
            {evaluation && (
              <div
                className="lesson-feedback"
                data-correct={evaluation.is_correct}
              >
                <p>{evaluation.feedback}</p>
                {evaluation.hint && (
                  <p>
                    <strong>Подсказка: </strong>
                    {evaluation.hint}
                  </p>
                )}
              </div>
            )}
          </section>
        );
      })}
    </div>
  );
}
