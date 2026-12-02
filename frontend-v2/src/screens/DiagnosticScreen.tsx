import { useState } from "react";
import {
  chooseDiagnosticLevel,
  completeDiagnostic,
  getDiagnosticState,
  startDiagnostic,
  submitDiagnostic,
  type DiagnosticResult,
  type DiagnosticState,
  type DiagnosticValue,
  type LevelChoice,
} from "../api/diagnostics";
import { errorText } from "../api/http";
import { getPath } from "../api/learning";
import type { LearningPath, LessonBlock, PublicLesson } from "../api/types";
import type { ExerciseAddress } from "../api/workspaces";
import { ErrorBanner, PageHeader } from "../components/common";
import { LessonBlockView } from "../components/LessonBlocks";

const CHOICE_LABELS: Record<LevelChoice, string> = {
  beginner: "Начать с нуля",
  easy: "Перейти на лёгкий уровень",
  normal: "Перейти на средний уровень",
  stay: "Продолжить на текущем уровне",
};

type DiagnosticProps = {
  path: LearningPath;
  state: DiagnosticState;
  onStateChange: (state: DiagnosticState) => void;
  onPathChange: (path: LearningPath) => void;
};

type QuestionProps = {
  block: LessonBlock;
  position: number;
  address: ExerciseAddress;
  value: DiagnosticValue | undefined;
  result: { block_id: string; is_correct: boolean } | undefined;
  disabled: boolean;
  onChange: (value: DiagnosticValue | undefined) => void;
};

function DiagnosticQuestion({
  block, position, address, value, result, disabled, onChange,
}: QuestionProps) {
  const unknown = value !== undefined && "unknown" in value;
  return (
    <section className="diagnostic-question">
      <h2>Задание {position}</h2>
      <LessonBlockView
        block={block}
        address={unknown ? undefined : address}
        value={unknown ? undefined : value}
        result={result && {
          ...result,
          feedback: "Ответ не засчитан. Можно исправить его или продолжить проверку.",
          hint: null,
        }}
        disabled={disabled || unknown}
        onAnswer={onChange}
      />
      <label className="diagnostic-unknown">
        <input
          type="checkbox"
          checked={unknown}
          disabled={disabled}
          onChange={(event) => onChange(event.target.checked ? { unknown: true } : undefined)}
        />
        Не знаю
      </label>
    </section>
  );
}

export function DiagnosticScreen({ path, state, onStateChange, onPathChange }: DiagnosticProps) {
  const [lesson, setLesson] = useState<PublicLesson | null>(null);
  const [answers, setAnswers] = useState<Record<string, DiagnosticValue>>({});
  const [result, setResult] = useState<DiagnosticResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function perform(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }

  async function open() {
    if (!state.level) throw new Error("Diagnostic level is missing");
    const opened = await startDiagnostic(path.id, state.level);
    setLesson(opened);
    setAnswers({});
    setResult(null);
  }

  async function submit() {
    if (!lesson) return;
    const submission = [];
    for (const block of lesson.blocks) {
      const value = answers[block.id];
      if (!value || ("text" in value && !value.text.trim())) {
        setError("Ответь на каждый вопрос или выбери «Не знаю».");
        return;
      }
      submission.push({ block_id: block.id, value });
    }
    const checked = await submitDiagnostic({
      pathId: path.id, lessonId: lesson.id, answers: submission,
    });
    setResult(checked);
  }

  async function complete() {
    if (!lesson) return;
    // Keep the result visible until the learner explicitly proceeds to the next test.
    setResult(await completeDiagnostic(path.id, lesson.id));
  }

  async function proceed() {
    onStateChange(await getDiagnosticState(path.id));
    setLesson(null);
    setResult(null);
  }

  async function choose(level: LevelChoice) {
    if (!state.decision_lesson_id) throw new Error("Diagnostic decision is missing");
    const selected = await chooseDiagnosticLevel({
      pathId: path.id,
      lessonId: state.decision_lesson_id,
      level,
    });
    if (selected.path_id) {
      onPathChange(await getPath(selected.path_id));
      return;
    }
    await proceed();
  }

  const completed = result?.status === "completed";
  const results = new Map(result?.results.map((item) => [item.block_id, item]));

  function changeAnswer(blockId: string, value: DiagnosticValue | undefined) {
    setResult(null);
    setAnswers((current) => {
      const next = { ...current };
      if (value) next[blockId] = value;
      else delete next[blockId];
      return next;
    });
  }

  let activity = (
    <button className="primary" disabled={busy} onClick={() => void perform(open)}>
      {busy ? "Открываем проверку…" : "Открыть проверку"}
    </button>
  );
  if (state.status === "decision_required") {
    activity = (
      <div className="diagnostic-actions">
        <p>Выбери, на каком уровне продолжить обучение.</p>
        {state.allowed_levels.map((level) => (
          <button
            key={level}
            className="outline"
            disabled={busy}
            onClick={() => void perform(() => choose(level))}
          >
            {CHOICE_LABELS[level]}
          </button>
        ))}
      </div>
    );
  } else if (lesson) {
    activity = (
      <>
        {lesson.blocks.map((block, index) => (
          <DiagnosticQuestion
            key={block.id}
            block={block}
            position={index + 1}
            address={{
              pathId: path.id,
              lessonId: lesson.id,
              blockId: block.id,
              diagnostic: true,
            }}
            value={answers[block.id]}
            result={results.get(block.id)}
            disabled={busy || completed}
            onChange={(value) => changeAnswer(block.id, value)}
          />
        ))}
        {result && (
          <p role="status">
            Заданий с ошибками за все попытки: {result.incorrect_count}. {result.warning}
          </p>
        )}
        <div className="diagnostic-actions">
          {!completed && (
            <button className="primary" disabled={busy} onClick={() => void perform(submit)}>
              {busy ? "Подождите…" : "Проверить ответы"}
            </button>
          )}
          {result && !completed && (
            <button className="outline" disabled={busy} onClick={() => void perform(complete)}>
              Завершить проверку
            </button>
          )}
          {completed && (
            <button className="primary" disabled={busy} onClick={() => void perform(proceed)}>
              Продолжить
            </button>
          )}
        </div>
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Проверка знаний"
        text={`${path.title} · завершено проверок: ${state.completed_lessons} из 3`}
      />
      {error && <ErrorBanner text={error} onClose={() => setError("")} />}
      <section className="panel lesson-body">
        <p>Перед курсом пройди три проверки по семь заданий. «Не знаю» считается ошибкой.</p>
        <p>Можно исправить ответы, но первая ошибка в задании останется в результате проверки.</p>
        {state.warning && !lesson && <p role="status">{state.warning}</p>}
        {activity}
      </section>
    </>
  );
}
