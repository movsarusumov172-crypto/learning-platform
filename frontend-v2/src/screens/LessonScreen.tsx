import { ArrowRight, ChevronLeft } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, errorText } from "../api/http";
import { startLesson, submitLesson } from "../api/learning";
import type {
  AnswerValue,
  LearningPath,
  LessonBlock,
  MapLesson,
  PublicLesson,
  SubmissionResult,
} from "../api/types";
import { ErrorBanner, PageHeader } from "../components/common";
import { ANSWERABLE, LessonBlockView } from "../components/LessonBlocks";

// The AI may still be writing the lesson; the server answers lesson_generating meanwhile.
const LESSON_RETRY_DELAY_MS = 5000;

type Tab = "theory" | "practice" | "test";
const TAB_LABELS: Record<Tab, string> = { theory: "Урок", practice: "Тренировка", test: "Задания" };

function tabOf(block: LessonBlock): Tab {
  if (block.type === "multiple_choice") return "test";
  if (block.type === "text_input" || block.type === "practice") return "practice";
  return "theory";
}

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
  const [tab, setTab] = useState<Tab>("theory");
  const [answers, setAnswers] = useState<Record<string, AnswerValue>>({});
  const [result, setResult] = useState<SubmissionResult | null>(null);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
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
  }, [path.id, lesson.id, attempt]);

  useEffect(() => {
    if (loading !== "generating") return;
    const timer = window.setTimeout(() => setAttempt((value) => value + 1), LESSON_RETRY_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [loading, attempt]);

  const tabs = useMemo(() => {
    const present = new Set((content?.blocks ?? []).map(tabOf));
    return (Object.keys(TAB_LABELS) as Tab[]).filter((name) => present.has(name));
  }, [content]);

  useEffect(() => {
    if (tabs.length && !tabs.includes(tab)) setTab(tabs[0]);
  }, [tabs, tab]);
  const exercises = (content?.blocks ?? []).filter((block) => ANSWERABLE.has(block.type));
  const done = result?.status === "completed";

  const submit = useCallback(async () => {
    const missing = exercises.filter((block) => !isAnswered(answers[block.id]));
    if (missing.length) {
      const where = [...new Set(missing.map((block) => `«${TAB_LABELS[tabOf(block)]}»`))];
      setError(`Ответь на все задания: осталось ${missing.length} (${where.join(", ")}).`);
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
  }, [answers, exercises, lesson.id, onCompleted]);

  const results = new Map((result?.results ?? []).map((item) => [item.block_id, item]));
  const visible = (content?.blocks ?? []).filter((block) => tabOf(block) === tab);
  const nextTab = tabs[tabs.indexOf(tab) + 1];

  return (
    <>
      <button className="back" onClick={onBack}>
        <ChevronLeft size={18} aria-hidden="true" /> Карта знаний
      </button>
      <PageHeader title={lesson.title} text={`${path.title} · ${position}`} />
      {error && <ErrorBanner text={error} onClose={() => setError("")} />}
      {loading !== "done" && (
        <p role="status" className="muted">
          {loading === "opening"
            ? "Открываем урок…"
            : "Урок ещё готовится. Откроем его автоматически через несколько секунд."}
        </p>
      )}
      {content && (
        <>
          <div className="lesson-tabs">
            {tabs.map((name) => (
              <button
                key={name}
                className={tab === name ? "active" : ""}
                onClick={() => setTab(name)}
              >
                {TAB_LABELS[name]}
              </button>
            ))}
          </div>
          <section className="panel lesson-body">
            {visible.map((block) => (
              <LessonBlockView
                key={block.id}
                block={block}
                value={answers[block.id]}
                result={results.get(block.id)}
                disabled={checking || done}
                onAnswer={(value) => setAnswers((current) => ({ ...current, [block.id]: value }))}
              />
            ))}
            {nextTab && (
              <button className="primary" onClick={() => setTab(nextTab)}>
                {tab === "theory" ? "Перейти к практике" : "Дальше"} <ArrowRight size={17} />
              </button>
            )}
            {!nextTab && exercises.length > 0 && !done && (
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
