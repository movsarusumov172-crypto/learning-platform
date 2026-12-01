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
import { lessonUrl } from "@/lib/course-routes";
import {
  firstAvailableLesson,
  getCourseProgress,
  getLearningPath,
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
