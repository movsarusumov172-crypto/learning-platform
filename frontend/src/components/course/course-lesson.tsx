"use client";

import Link from "next/link";
import { ArrowLeft, ArrowRight, Check } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { LessonRenderer } from "@/components/lesson/lesson-renderer";
import { Button, Notice } from "@/components/ui";
import { courseUrl, lessonUrl } from "@/lib/course-routes";
import {
  firstAvailableLesson,
  getLearningPath,
  LearningApiError,
  startCourseLesson,
  submitLessonAnswers,
  type SubmissionResult,
} from "@/lib/learning-api";
import type {
  AnswerValue,
  LessonAnswer,
  PublicLesson,
} from "@/lib/lesson-content";

type Screen =
  | { kind: "loading" }
  | { kind: "lesson"; lesson: PublicLesson }
  | { kind: "message" | "error" | "diagnostic" | "generating"; message: string };

// The AI writes the lesson in the background; ask again until it is ready.
const LESSON_RETRY_DELAY_MS = 5000;

export function CourseLessonPage({
  pathId,
  lessonId,
}: {
  pathId: string;
  lessonId: string;
}) {
  const [screen, setScreen] = useState<Screen>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const request = new AbortController();
    async function open() {
      try {
        const path = await getLearningPath(pathId, request.signal);
        const entry = path.stages
          .flatMap((stage) => stage.lessons)
          .find(({ id }) => id === lessonId);
        if (request.signal.aborted) return;
        if (
          !entry ||
          entry.status === "locked" ||
          entry.status === "completed"
        ) {
          setScreen({
            kind: "message",
            message: !entry
              ? "Урок не найден."
              : entry.status === "locked"
                ? "Сначала пройди предыдущий урок."
                : "Этот урок уже пройден.",
          });
          return;
        }
        const lesson = await startCourseLesson(
          pathId,
          lessonId,
          request.signal,
        );
        if (!request.signal.aborted) setScreen({ kind: "lesson", lesson });
      } catch (error) {
        if (request.signal.aborted) return;
        if (error instanceof LearningApiError && error.code === "lesson_generating") {
          setScreen({ kind: "generating", message: error.message });
          return;
        }
        const unavailable =
          error instanceof LearningApiError &&
          ["lesson_locked", "lesson_completed", "lesson_not_found"].includes(
            error.code,
          );
        setScreen({
          kind: error instanceof LearningApiError && error.code === "diagnostic_required"
            ? "diagnostic"
            : unavailable ? "message" : "error",
          message:
            error instanceof Error ? error.message : "Не удалось открыть урок.",
        });
      }
    }
    void open();
    return () => request.abort();
  }, [pathId, lessonId, attempt]);

  useEffect(() => {
    if (screen.kind !== "generating") return;
    const timer = window.setTimeout(
      () => setAttempt((value) => value + 1),
      LESSON_RETRY_DELAY_MS,
    );
    return () => window.clearTimeout(timer);
  }, [screen]);

  return (
    <main id="main" className="shell learning-shell">
      <Link href={courseUrl(pathId)} className="text-link learning-back">
        <ArrowLeft size={17} /> Карта курса
      </Link>
      {screen.kind === "loading" && <p role="status">Открываем урок…</p>}
      {screen.kind === "generating" && <p role="status">{screen.message}</p>}
      {(screen.kind === "message" || screen.kind === "error" || screen.kind === "diagnostic") && (
        <Notice
          tone={screen.kind === "error" ? "error" : "info"}
          title={screen.message}
        />
      )}
      {screen.kind === "diagnostic" && <Link className="button button-primary" href={`${courseUrl(pathId)}/diagnostics`}>Пройти диагностику</Link>}
      {screen.kind === "error" && (
        <Button
          className="learning-retry"
          onClick={() => {
            setScreen({ kind: "loading" });
            setAttempt((value) => value + 1);
          }}
        >
          Повторить
        </Button>
      )}
      {screen.kind === "lesson" && <LessonExercise key={screen.lesson.id} lesson={screen.lesson} />}
    </main>
  );
}

function LessonExercise({ lesson }: { lesson: PublicLesson }) {
  const [answers, setAnswers] = useState<Record<string, AnswerValue>>({});
  const [result, setResult] = useState<SubmissionResult>();
  const [nextId, setNextId] = useState<string>();
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");
  const [stepMode, setStepMode] = useState(false);
  const [stepIndex, setStepIndex] = useState(0);
  const inFlight = useRef<AbortController | null>(null);
  const resultRef = useRef<HTMLDivElement>(null);
  const interactive = lesson.blocks.filter(
    ({ type }) =>
      type === "multiple_choice" ||
      type === "text_input" ||
      type === "practice",
  );
  const submission = interactive.flatMap<LessonAnswer>((block) => {
    const value = answers[block.id];
    if (!value) return [];
    if (block.type === "multiple_choice")
      return "option_id" in value ? [{ block_id: block.id, value }] : [];
    return "text" in value && value.text.trim()
      ? [{ block_id: block.id, value }]
      : [];
  });
  const done = result?.status === "completed";
  const canCheck =
    interactive.length > 0 &&
    submission.length === interactive.length &&
    !checking &&
    !done;

  useEffect(() => () => inFlight.current?.abort(), []);
  useEffect(() => {
    if (result) resultRef.current?.focus();
  }, [result]);

  async function check() {
    if (!canCheck || inFlight.current) return;
    const request = new AbortController();
    inFlight.current = request;
    setChecking(true);
    setError("");
    try {
      const evaluated = await submitLessonAnswers(
        lesson.id,
        submission,
        request.signal,
      );
      if (request.signal.aborted) return;
      setResult(evaluated);

      if (
        evaluated.status === "completed" &&
        evaluated.progress.completed_lessons < evaluated.progress.total_lessons
      ) {
        // The server owns unlocking; read its latest map before offering the next lesson.
        const path = await getLearningPath(
          lesson.path_id,
          request.signal,
        ).catch(() => undefined);
        if (!request.signal.aborted && path)
          setNextId(firstAvailableLesson(path)?.id);
      }
    } catch (error) {
      if (!request.signal.aborted)
        setError(
          error instanceof Error
            ? error.message
            : "Не удалось проверить ответы.",
        );
    } finally {
      if (!request.signal.aborted) setChecking(false);
      inFlight.current = null;
    }
  }

  return (
    <>
      <header className="learning-banner">
        <p className="learning-kicker">Урок</p>
        <h1>{lesson.title}</h1>
        {interactive.length > 0 && (
          <p>Прочитай материал и ответь на все задания.</p>
        )}
      </header>
      {interactive.length > 1 && <div className="step-mode-bar">
        <div>
          <strong>Задания по одному</strong>
          <span>Код можно проверить сразу под редактором. В конце заверши весь урок.</span>
        </div>
        <button type="button" className="button button-secondary" aria-pressed={stepMode} onClick={() => setStepMode((value) => !value)}>{stepMode ? "Показать все" : "По одному"}</button>
      </div>}
      <form
        className="learning-exercise"
        onSubmit={(event) => {
          event.preventDefault();
          void check();
        }}
      >
        <LessonRenderer
          context={{ pathId: lesson.path_id, lessonId: lesson.id }}
          onPracticePassed={(id) => {
            const index = interactive.findIndex((block) => block.id === id);
            const next = interactive[index + 1];
            if (!next) return;
            if (stepMode) setStepIndex(index + 1);
            else document.getElementById(`lesson-block-${next.id}`)?.focus();
          }}
          blocks={stepMode ? lesson.blocks.filter((block) => !interactive.some((item) => item.id === block.id) || block.id === interactive[stepIndex]?.id) : lesson.blocks}
          answers={answers}
          feedback={result?.results}
          disabled={checking || done}
          onAnswer={(id, value) => {
            setAnswers((current) => ({ ...current, [id]: value }));
            setError("");
          }}
        />
        {stepMode && interactive.length > 1 && <nav className="step-navigation" aria-label="Навигация по заданиям">
          <Button variant="secondary" disabled={stepIndex === 0} onClick={() => setStepIndex((index) => index - 1)}>Назад</Button>
          <span aria-live="polite">Задание {stepIndex + 1} из {interactive.length}</span>
          <Button variant="secondary" disabled={stepIndex === interactive.length - 1} onClick={() => setStepIndex((index) => index + 1)}>Далее</Button>
        </nav>}
        <div className="learning-submit">
          {error && <Notice tone="error" title={error} />}
          {result && (
            <div className="learning-result" tabIndex={-1} ref={resultRef}>
              <Notice title={done ? "Урок пройден" : "Результат проверки"}>
                <p>{result.feedback}</p>
                <p>
                  Верных ответов: {result.score.value} из {result.score.maximum}
                  .
                </p>
                <p>
                  Пройдено {result.progress.completed_lessons} из{" "}
                  {result.progress.total_lessons} уроков.
                </p>
              </Notice>
              {done && (
                <aside className="auth-offer" aria-label="Регистрация">
                  <div>
                    <h3>Хочешь создать аккаунт?</h3>
                    <p>Можно продолжить без регистрации.</p>
                  </div>
                  <Link
                    href="/auth/register"
                    className="button button-secondary"
                  >
                    Создать аккаунт
                  </Link>
                  <Link href="/auth/login" className="text-link">
                    Войти
                  </Link>
                </aside>
              )}
            </div>
          )}
          {done ? (
            <Link
              href={
                nextId
                  ? lessonUrl(lesson.path_id, nextId)
                  : courseUrl(lesson.path_id)
              }
              className="button button-primary"
            >
              <Check size={18} /> {nextId ? "Следующий урок" : "К карте курса"}
            </Link>
          ) : (
            interactive.length > 0 && (
              <div className="learning-check">
                <span>
                  Ответов: {submission.length} из {interactive.length}
                </span>
                <Button type="submit" disabled={!canCheck}>
                  {checking ? "Проверяем…" : "Проверить ответы"}{" "}
                  <ArrowRight size={17} />
                </Button>
              </div>
            )
          )}
        </div>
      </form>
    </>
  );
}
