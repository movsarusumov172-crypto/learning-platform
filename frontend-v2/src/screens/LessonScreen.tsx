import { ChevronLeft } from "lucide-react";
import { useEffect, useState } from "react";
import { ApiError, errorText } from "../api/http";
import { startLesson, submitLesson } from "../api/learning";
import type {
  AnswerValue,
  LearningPath,
  MapLesson,
  PublicLesson,
  SubmissionResult,
} from "../api/types";
import { ErrorBanner, PageHeader } from "../components/common";
import { GenerationState } from "../components/GenerationState";
import { ANSWERABLE, LessonBlockView } from "../components/LessonBlocks";

// The AI may still be writing the lesson; the server answers lesson_generating meanwhile.
const LESSON_RETRY_DELAY_MS = 5000;

function isAnswered(value: AnswerValue | undefined): boolean {
  if (!value) return false;
  return "option_id" in value || value.text.trim().length > 0;
}

type LessonProps = {
  path: LearningPath;
  lesson: MapLesson;
  position: string;
  onBack: () => void;
  onCompleted: () => void;
};

export function LessonScreen({ path, lesson, position, onBack, onCompleted }: LessonProps) {
  const [content, setContent] = useState<PublicLesson | null>(null);
  const [loading, setLoading] = useState<"opening" | "generating" | "done">("opening");
  const [attempt, setAttempt] = useState(0);
  const [answers, setAnswers] = useState<Record<string, AnswerValue>>({});
  const [result, setResult] = useState<SubmissionResult | null>(null);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (lesson.status === "completed") {
      setLoading("done");
      return;
    }
    let cancelled = false;
    setError("");
    startLesson(path.id, lesson.id)
      .then((opened) => {
        if (cancelled) return;
        setContent(opened);
        setLoading("done");
      })
      .catch((cause: unknown) => {
        if (cancelled) return;
        const generating = cause instanceof ApiError && cause.code === "lesson_generating";
        setLoading(generating ? "generating" : "done");
        if (!generating) setError(errorText(cause));
      });
    return () => {
      cancelled = true;
    };
  }, [path.id, lesson.id, lesson.status, attempt]);

  useEffect(() => {
    if (loading !== "generating") return;
    const timer = window.setTimeout(() => setAttempt((value) => value + 1), LESSON_RETRY_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [loading, attempt]);

  const exercises = (content?.blocks ?? []).filter((block) => ANSWERABLE.has(block.type));
  const done = result?.status === "completed" || lesson.status === "completed";

  async function submit() {
    const missing = exercises.filter((block) => !isAnswered(answers[block.id]));
    if (missing.length) {
      setError(`Ответь на все задания: осталось ${missing.length}.`);
      return;
    }
    setChecking(true);
    setError("");
    try {
      const submission = exercises.map((block) => ({
        block_id: block.id,
        value: answers[block.id],
      }));
      const checked = await submitLesson(lesson.id, submission);
      setResult(checked);
      if (checked.status === "completed") onCompleted();
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setChecking(false);
    }
  }

  const results = new Map((result?.results ?? []).map((item) => [item.block_id, item]));

  return (
    <>
      <button className="back" onClick={onBack}>
        <ChevronLeft size={18} aria-hidden="true" /> Карта знаний
      </button>
      <PageHeader title={lesson.title} text={`${path.title} · ${position}`} />
      {error && <ErrorBanner text={error} onClose={() => setError("")} />}
      {loading === "done" && !content && !done && (
        <button className="outline" onClick={() => {
          setLoading("opening");
          setAttempt((current) => current + 1);
        }}>
          Повторить открытие урока
        </button>
      )}
      {done && !content && <p role="status">Урок пройден. Результат сохранён на сервере.</p>}
      {loading !== "done" && (
        <GenerationState
          variant="lesson"
          title={loading === "opening" ? "Открываем урок…" : "Готовим урок"}
          description="Урок откроется автоматически, когда будет готов."
        />
      )}
      {content && (
        <>
          <section className="panel lesson-body">
            {content.blocks.map((block) => (
              <LessonBlockView
                key={block.id}
                block={block}
                address={{ pathId: path.id, lessonId: lesson.id, blockId: block.id }}
                value={answers[block.id]}
                result={results.get(block.id)}
                disabled={checking || done}
                onAnswer={(value) => {
                  setResult(null);
                  setAnswers((current) => ({ ...current, [block.id]: value }));
                }}
              />
            ))}
            {exercises.length > 0 && !done && (
              <button className="primary" disabled={checking} onClick={() => void submit()}>
                {checking ? "Проверяем ответы…" : "Проверить ответы"}
              </button>
            )}
            {result && (
              <div className="feedback" role="status">
                {result.feedback} Верно {result.score.value} из {result.score.maximum}.
                {done && (
                  <button className="subtle" onClick={onBack}>
                    К карте знаний
                  </button>
                )}
              </div>
            )}
          </section>
        </>
      )}
    </>
  );
}
