"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getCourseProgress, type Progress } from "@/lib/learning-api";

type Course = { id: string; title: string; progress?: Progress };

export default function AccountPage() {
  const [courses, setCourses] = useState<Course[]>();
  const [error, setError] = useState("");
  const [loginRequired, setLoginRequired] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const response = await fetch("/api/v1/auth/me/learning-paths", { credentials: "include", cache: "no-store", signal: controller.signal });
        if (response.status === 401) { setLoginRequired(true); return; }
        if (!response.ok) throw new Error("Не удалось загрузить прогресс. Попробуй позже.");
        const data: unknown = await response.json();
        if (!data || typeof data !== "object" || !("learning_paths" in data) || !Array.isArray(data.learning_paths)) throw new Error("Не удалось прочитать список курсов.");
        const paths = data.learning_paths as unknown[];
        if (!paths.every((path) => path && typeof path === "object" && "id" in path && typeof path.id === "string" && "title" in path && typeof path.title === "string")) throw new Error("Не удалось прочитать список курсов.");
        const result = await Promise.all(paths.map(async (path) => {
          const course = path as Course;
          const progress = await getCourseProgress(course.id, controller.signal).catch(() => undefined);
          return { id: course.id, title: course.title, progress };
        }));
        if (!controller.signal.aborted) setCourses(result);
      } catch (cause) {
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Не удалось загрузить прогресс.");
      }
    }
    void load();
    return () => controller.abort();
  }, []);
  return <main id="main" className="shell learning-shell account-progress">
    <header className="learning-banner"><p className="learning-kicker">Личный кабинет</p><h1>Мой прогресс</h1><p>Курсы и результаты твоего аккаунта.</p></header>
    {loginRequired && <p>Войди в аккаунт, чтобы увидеть свой прогресс. <Link className="text-link" href="/auth/login">Войти</Link></p>}
    {error && <p role="alert">{error}</p>}
    {!courses && !error && !loginRequired && <p role="status">Загружаем курсы…</p>}
    {courses?.length === 0 && <p>Здесь появятся твои курсы. <Link className="text-link" href="/">Выбрать направление</Link></p>}
    {courses?.map((course) => <section key={course.id} className="account-course"><h2>{course.title}</h2>{course.progress ? <><p>Пройдено {course.progress.completed_lessons} из {course.progress.total_lessons} уроков</p><progress max={course.progress.total_lessons || 1} value={course.progress.completed_lessons} aria-label={`Прогресс курса ${course.title}`} /></> : <p>Прогресс временно недоступен.</p>}<Link className="text-link" href={`/courses/${encodeURIComponent(course.id)}`}>Открыть курс →</Link></section>)}
  </main>;
}
