"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { LessonRenderer } from "@/components/lesson/lesson-renderer";
import { Button, Notice } from "@/components/ui";
import { courseUrl } from "@/lib/course-routes";
import { startDiagnostic, submitDiagnostic, type DiagnosticLevel, type DiagnosticResult } from "@/lib/learning-api";
import type { AnswerValue, LessonAnswer, PublicLesson } from "@/lib/lesson-content";

const levels: { value: DiagnosticLevel; name: string }[] = [
  { value: "easy", name: "Лёгкий" }, { value: "normal", name: "Нормальный" }, { value: "hard", name: "Сложный" },
];

export function DiagnosticScreen({ pathId }: { pathId: string }) {
  const [level, setLevel] = useState<DiagnosticLevel>();
  const [lesson, setLesson] = useState<PublicLesson>();
  const [answers, setAnswers] = useState<Record<string, AnswerValue>>({});
  const [result, setResult] = useState<DiagnosticResult>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function begin(choice: DiagnosticLevel) {
    if (busy) return;
    const controller = new AbortController(); request.current = controller;
    setBusy(true); setError(""); setLesson(undefined); setAnswers({}); setResult(undefined); setLevel(choice);
    try { setLesson(await startDiagnostic(pathId, choice, controller.signal)); }
    catch (cause) { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Не удалось открыть проверку."); }
    finally { if (!controller.signal.aborted) setBusy(false); request.current = null; }
  }

  const submission = lesson?.blocks.flatMap<LessonAnswer>((block) => {
    const value = answers[block.id];
    if (!value) return [];
    if (block.type === "multiple_choice") return "option_id" in value ? [{ block_id: block.id, value }] : [];
    return "text" in value && value.text.trim() ? [{ block_id: block.id, value }] : [];
  }) ?? [];

  async function check() {
    if (!lesson || busy || result || submission.length !== 7) return;
    const controller = new AbortController(); request.current = controller;
    setBusy(true); setError("");
    try { setResult(await submitDiagnostic(pathId, lesson.id, submission, controller.signal)); }
    catch (cause) { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Не удалось проверить ответы."); }
    finally { if (!controller.signal.aborted) setBusy(false); request.current = null; }
  }

  return <main id="main" className="shell learning-shell diagnostic-screen">
    <Link href={courseUrl(pathId)} className="text-link learning-back">← Карта курса</Link>
    <header className="learning-banner"><p className="learning-kicker">Проверка знаний</p><h1>Узнай, что уже умеешь</h1><p>Выбери сложность и ответь на семь заданий. Уровень курса после проверки не изменится.</p></header>
    {!lesson && <section className="diagnostic-picker" aria-label="Выбор сложности"><h2>Сложность проверки</h2><div className="diagnostic-levels">{levels.map((item) => <Button key={item.value} variant="secondary" disabled={busy} onClick={() => void begin(item.value)}>{item.name}</Button>)}</div></section>}
    {busy && <p role="status">{lesson ? "Проверяем ответы… Это может занять время." : "Готовим задания… Это может занять время."}</p>}
    {error && <Notice tone="error" title={error} />}
    {lesson && <form className="learning-exercise" onSubmit={(event) => { event.preventDefault(); void check(); }}>
      <p className="diagnostic-level-label">{levels.find((item) => item.value === level)?.name} уровень · 7 заданий</p>
      <LessonRenderer blocks={lesson.blocks} answers={answers} disabled={busy || Boolean(result) || lesson.status === "completed"} feedback={result?.results.map((item) => ({ ...item, feedback: item.is_correct ? "Верно" : "Есть ошибка", hint: null }))} onAnswer={(id, value) => { setAnswers((current) => ({ ...current, [id]: value })); setError(""); }} />
      {!result && lesson.status !== "completed" && <div className="learning-submit"><span>Ответов: {submission.length} из 7</span><Button type="submit" disabled={busy || submission.length !== 7}>Проверить ответы</Button></div>}
      {lesson.status === "completed" && !result && <Notice title="Эта проверка уже завершена"><p>Можно начать следующую проверку того же уровня.</p></Notice>}
      {result && <div className="learning-result" role="status"><Notice title="Проверка завершена"><p>Ошибочных заданий: {result.incorrect_count} из 7.</p>{result.warning && <p>{result.warning}</p>}{result.suggest_lower_level && <p>Две проверки на этом уровне показали много ошибок. Можешь попробовать более лёгкую проверку; уровень курса останется прежним.</p>}</Notice></div>}
    </form>}
    {(result || lesson?.status === "completed") && <div className="diagnostic-next"><Button variant="secondary" onClick={() => level && void begin(level)} disabled={busy}>Следующая проверка</Button>{result?.suggest_lower_level && level !== "easy" && <Button variant="secondary" onClick={() => void begin(level === "hard" ? "normal" : "easy")} disabled={busy}>Попробовать легче</Button>}</div>}
  </main>;
}
