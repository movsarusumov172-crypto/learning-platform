"use client";

import { ArrowRight, BookOpen } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Button, Notice } from "@/components/ui";
import { courseUrl, lessonUrl } from "@/lib/course-routes";
import {
  createLearningPath,
  firstAvailableLesson,
  getLearningPath,
  getCourseProgress,
  isReadyCourse,
  LearningApiError,
  type LearningPath,
} from "@/lib/learning-api";
import type { LearningDraft } from "@/lib/onboarding";

function message(error: unknown, fallback: string) {
  return error instanceof Error && error.name === "Error"
    ? error.message
    : fallback;
}

export function SavedCourse({
  draft,
  onCourse,
}: {
  draft: LearningDraft;
  onCourse: (path: LearningPath) => void;
}) {
  const [path, setPath] = useState<LearningPath>();
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string>();
  const [lostCourse, setLostCourse] = useState(false);
  const [trialFinished, setTrialFinished] = useState(false);
  const createRequest = useRef<AbortController | null>(null);
  const { pathId } = draft;

  useEffect(() => () => createRequest.current?.abort(), []);

  useEffect(() => {
    if (!path || !isReadyCourse(path)) return;
    const request = new AbortController();
    getCourseProgress(path.id, request.signal)
      .then((progress) => {
        if (!request.signal.aborted)
          setTrialFinished(progress.completed_lessons > 0);
      })
      .catch(() => {
        if (!request.signal.aborted) setTrialFinished(false);
      });
    return () => request.abort();
  }, [path]);

  useEffect(() => {
    if (!pathId || creating || error || (path && path.status !== "generating"))
      return;
    const request = new AbortController();
    const timer = window.setTimeout(
      async () => {
        try {
          const freshPath = await getLearningPath(pathId, request.signal);
          if (!request.signal.aborted) {
            setPath(freshPath);
            onCourse(freshPath);
          }
        } catch (error) {
          if (!request.signal.aborted) {
            setLostCourse(
              error instanceof LearningApiError &&
                (error.code === "path_not_found" ||
                  error.code === "guest_session_required"),
            );
            setError(
              message(error, "Не удалось обновить курс. Попробуй ещё раз."),
            );
          }
        }
      },
      path ? 3000 : 0,
    );
    return () => {
      window.clearTimeout(timer);
      request.abort();
    };
  }, [pathId, path, creating, error, onCourse]);

  async function generate() {
    if (createRequest.current || !draft.level || !draft.diagnosticLevel) return;
    const request = new AbortController();
    createRequest.current = request;
    setCreating(true);
    setError(undefined);
    try {
      const newPath = await createLearningPath(
        { ...draft, level: draft.level },
        request.signal,
      );
      if (!request.signal.aborted) {
        setLostCourse(false);
        setPath(newPath);
        onCourse(newPath);
      }
    } catch (error) {
      if (!request.signal.aborted)
        setError(
          message(error, "Не удалось сформировать курс. Попробуй ещё раз."),
        );
    } finally {
      if (!request.signal.aborted) setCreating(false);
      createRequest.current = null;
    }
  }

  const failed = path?.status === "failed";
  const lesson = path ? firstAvailableLesson(path) : undefined;
  const waiting =
    creating ||
    (!error && (path?.status === "generating" || (Boolean(pathId) && !path)));
  const diagnosticUrl = path && draft.diagnosticLevel && draft.diagnosticLevel !== "start_from_zero"
    ? `${courseUrl(path.id)}/diagnostics?level=${draft.diagnosticLevel}`
    : undefined;

  return (
    <section className="saved-course" aria-labelledby="saved-course-title">
      <h2 id="saved-course-title">{path?.title || "Учебная программа"}</h2>
      {waiting && (
        <p role="status">
          {creating || path
            ? "Формируем курс по твоей теме…"
            : "Загружаем курс…"}
        </p>
      )}
      {error && <Notice tone="error" title={error} />}
      {failed && !waiting && !error && (
        <Notice tone="error" title="Курс не удалось сформировать" />
      )}
      {!waiting && !path && !draft.diagnosticLevel && <Notice title="Сначала выбери способ старта"><p>Укажи, начать ли с нуля или пройти проверку знаний.</p></Notice>}
      {!waiting && (error || failed || !path) && (
        <Button
          disabled={!draft.diagnosticLevel}
          onClick={
            pathId && !failed && !lostCourse
              ? () => setError(undefined)
              : generate
          }
        >
          {lostCourse
            ? "Создать новый курс"
            : error || failed
              ? "Попробовать ещё раз"
              : "Сформировать курс"}{" "}
          <ArrowRight size={17} aria-hidden="true" />
        </Button>
      )}
      {!waiting && !error && path?.status === "active" && !lesson && (
        <p>В этом курсе пока нет доступных уроков.</p>
      )}
      {!waiting && !error && path?.status === "completed" && (
        <p>Курс завершён.</p>
      )}
      {!waiting && !error && path && isReadyCourse(path) && diagnosticUrl && (
        <p className="diagnostic-required-note">Перед обычными уроками пройди обязательную проверку: 3 коротких урока по 7 заданий.</p>
      )}
      {!waiting && !error && path && lesson && (
        <>
          <p>
            Следующий доступный урок: <strong>{lesson.title}</strong>
          </p>
          <Link href={diagnosticUrl ?? lessonUrl(path.id, lesson.id)} className="button button-primary">
            <BookOpen size={18} aria-hidden="true" /> {diagnosticUrl ? "Начать проверку знаний" : "Попробовать курс"}
          </Link>
        </>
      )}
      {!waiting && !error && path && isReadyCourse(path) && (
        <>
          <Link href={courseUrl(path.id)} className="text-link">
            Открыть карту курса
          </Link>
          {trialFinished && (
            <aside className="auth-offer" aria-label="Регистрация">
              <div>
                <h3>Хочешь создать аккаунт?</h3>
                <p>Можно продолжить без регистрации.</p>
              </div>
              <Link href="/auth/register" className="button button-secondary">
                Создать аккаунт
              </Link>
              <Link href="/auth/login" className="text-link">
                Войти
              </Link>
            </aside>
          )}
        </>
      )}
    </section>
  );
}
