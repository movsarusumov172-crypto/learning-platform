"use client";

import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Check,
  LockKeyhole,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Button, Notice } from "@/components/ui";
import { courseUrl, lessonUrl } from "@/lib/course-routes";
import {
  firstAvailableLesson,
  getCourseProgress,
  getCourseStatistics,
  getDiagnosticState,
  getLearningPath,
  type CourseStatistics,
  type DiagnosticState,
  type LearningPath,
  type Progress,
} from "@/lib/learning-api";

const statusNames = {
  locked: "Закрыт",
  available: "Доступен",
  in_progress: "В процессе",
  completed: "Пройден",
};

export function CourseMap({ pathId }: { pathId: string }) {
  const [data, setData] = useState<{
    path: LearningPath;
    progress: Progress;
  }>();
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [statistics, setStatistics] = useState<CourseStatistics>();
  const [statisticsError, setStatisticsError] = useState("");
  const [diagnostic, setDiagnostic] = useState<DiagnosticState>();

  useEffect(() => {
    const request = new AbortController();
    Promise.all([
      getLearningPath(pathId, request.signal),
      getCourseProgress(pathId, request.signal),
    ])
      .then(([path, progress]) => {
        if (!request.signal.aborted) setData({ path, progress });
      })
      .catch((cause: unknown) => {
        if (!request.signal.aborted)
          setError(
            cause instanceof Error ? cause.message : "Не удалось открыть курс.",
          );
      });
    return () => request.abort();
  }, [pathId, attempt]);

  useEffect(() => {
    const request = new AbortController();
    getDiagnosticState(pathId, request.signal).then((value) => {
      if (!request.signal.aborted) setDiagnostic(value);
    }).catch(() => {
      if (!request.signal.aborted) setDiagnostic(undefined);
    });
    return () => request.abort();
  }, [pathId, attempt]);

  useEffect(() => {
    const request = new AbortController();
    getCourseStatistics(pathId, request.signal).then((value) => {
      if (!request.signal.aborted) { setStatistics(value); setStatisticsError(""); }
    }).catch((cause: unknown) => {
      if (!request.signal.aborted) setStatisticsError(cause instanceof Error ? cause.message : "Не удалось загрузить статистику.");
    });
    return () => request.abort();
  }, [pathId, attempt]);

  const next = data ? firstAvailableLesson(data.path) : undefined;

  return (
    <main id="main" className="shell learning-shell">
      <Link href="/onboarding" className="text-link learning-back">
        <ArrowLeft size={17} /> Мой маршрут
      </Link>
      {!data && !error && <p role="status">Загружаем курс и прогресс…</p>}
      {error && (
        <>
          <Notice tone="error" title={error} />
          <Button
            className="learning-retry"
            onClick={() => {
              setError("");
              setAttempt((value) => value + 1);
            }}
          >
            Повторить
          </Button>
        </>
      )}
      {data && (
        <>
          <header className="learning-banner">
            <p className="learning-kicker">Карта курса</p>
            <h1>{data.path.title}</h1>
            <div className="learning-progress">
              <span>
                Пройдено {data.progress.completed_lessons} из{" "}
                {data.progress.total_lessons} уроков
              </span>
              <progress
                max={data.progress.total_lessons || 1}
                value={data.progress.completed_lessons}
                aria-label="Прогресс курса"
              />
            </div>
            {next && (
              <Link
                className="button button-primary"
                href={lessonUrl(pathId, next.id)}
              >
                Продолжить курс <ArrowRight size={17} />
              </Link>
            )}
            {data.path.status === "completed" && (
              <p className="learning-kicker">
                <Check size={18} /> Курс завершён
              </p>
            )}
            {data.path.status === "generating" && (
              <p role="status">
                Курс ещё формируется. Последний статус доступен в «Моём
                маршруте».
              </p>
            )}
            {data.path.status === "failed" && (
              <p>Курс не удалось сформировать.</p>
            )}
          </header>
          <section className="course-insights" aria-label="Проверка знаний и статистика">
            <div><h2>{diagnostic && diagnostic.status !== "not_required" && !diagnostic.lesson_access ? "Обязательная диагностика" : "Проверка знаний"}</h2><p>{diagnostic && diagnostic.status !== "not_required" && !diagnostic.lesson_access ? `Завершено уроков: ${diagnostic.completed_lessons} из 3. Обычные уроки откроются после проверки.` : "Семь заданий выбранной сложности. Результат поможет решить, что повторить."}</p><Link className="button button-secondary" href={`${courseUrl(pathId)}/diagnostics`}>{diagnostic && diagnostic.status !== "not_required" && !diagnostic.lesson_access ? "Продолжить диагностику" : "Начать проверку"} <ArrowRight size={17} /></Link></div>
            <div><h2>Мой прогресс</h2>{statistics ? <><p>Уроков пройдено: {statistics.completed_lessons} из {statistics.total_lessons}</p><p>Верных ответов: {statistics.correct_answers} · Ошибочных: {statistics.incorrect_answers}</p><p>Учитываются все оценённые попытки, включая повторные.</p>{statistics.errors.length > 0 && <details><summary>История ошибок ({statistics.errors.length})</summary><ul>{statistics.errors.slice(0, 10).map((item) => <li key={`${item.attempt_id}-${item.block_id}`}><strong>{item.lesson_title}</strong>: {item.feedback}{item.hint && ` Подсказка: ${item.hint}`}</li>)}</ul></details>}</> : <p role="status">{statisticsError || "Загружаем статистику…"}</p>}</div>
          </section>
          {data.path.stages.map((stage) => (
            <section
              key={stage.id}
              className="learning-stage"
              aria-label={stage.title}
            >
              <h2>{stage.title}</h2>
              <ol>
                {stage.lessons.map((lesson) => {
                  const Icon =
                    lesson.status === "completed"
                      ? Check
                      : lesson.status === "locked"
                        ? LockKeyhole
                        : BookOpen;
                  const content = (
                    <>
                      <span className="learning-lesson-icon">
                        <Icon size={20} aria-hidden="true" />
                      </span>
                      <span>
                        <strong>{lesson.title}</strong>
                        <small>{statusNames[lesson.status]}</small>
                      </span>
                    </>
                  );
                  return (
                    <li key={lesson.id}>
                      {lesson.status === "available" ||
                      lesson.status === "in_progress" ? (
                        <Link
                          className="learning-lesson-row"
                          href={lessonUrl(pathId, lesson.id)}
                        >
                          {content}
                          <ArrowRight size={18} aria-hidden="true" />
                        </Link>
                      ) : (
                        <div
                          className="learning-lesson-row"
                          data-status={lesson.status}
                        >
                          {content}
                        </div>
                      )}
                    </li>
                  );
                })}
              </ol>
            </section>
          ))}
        </>
      )}
    </main>
  );
}
