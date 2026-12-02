"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { LessonRenderer } from "@/components/lesson/lesson-renderer";
import { Button, Notice } from "@/components/ui";
import { courseUrl, lessonUrl } from "@/lib/course-routes";
import {
  chooseDiagnosticLevel,
  completeDiagnostic,
  firstAvailableLesson,
  getDiagnosticState,
  getLearningPath,
  startDiagnostic,
  submitDiagnostic,
  type DiagnosticChoiceLevel,
  type DiagnosticLevel,
  type DiagnosticResult,
  type DiagnosticState,
} from "@/lib/learning-api";
import type { AnswerValue, LessonAnswer, PublicLesson } from "@/lib/lesson-content";

const levels: { value: DiagnosticLevel; name: string }[] = [
  { value: "easy", name: "Лёгкий" }, { value: "normal", name: "Нормальный" }, { value: "hard", name: "Сложный" },
];
const levelNames: Record<DiagnosticLevel, string> = { easy: "лёгкий", normal: "нормальный", hard: "сложный" };
const choiceLabels: Record<DiagnosticChoiceLevel, string> = {
  stay: "Остаться на текущем уровне",
  beginner: "Начать с нуля",
  easy: "Перейти на лёгкий уровень",
  normal: "Перейти на нормальный уровень",
  hard: "Перейти на сложный уровень",
};

export function DiagnosticScreen({ pathId }: { pathId: string }) {
  const router = useRouter();
  const search = useSearchParams();
  const requestedLevel = search.get("level");
  const [state, setState] = useState<DiagnosticState>();
  const [level, setLevel] = useState<DiagnosticLevel>();
  const [lesson, setLesson] = useState<PublicLesson>();
  const [answers, setAnswers] = useState<Record<string, AnswerValue>>({});
  const [result, setResult] = useState<DiagnosticResult>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [retryOperation, setRetryOperation] = useState<"restore" | "start" | "submit" | "complete" | "choice" | null>(null);
  const lastChoice = useRef<DiagnosticChoiceLevel | undefined>(undefined);
  const [trialUrl, setTrialUrl] = useState<string>();
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  const begin = useCallback(async (choice: DiagnosticLevel) => {
    if (busy) return;
    const controller = new AbortController(); request.current = controller;
    setBusy(true); setError(""); setRetryOperation("start"); setLesson(undefined); setAnswers({}); setResult(undefined); setLevel(choice);
    try { setLesson(await startDiagnostic(pathId, choice, controller.signal)); setRetryOperation(null); }
    catch (cause) { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Не удалось открыть проверку."); }
    finally { if (!controller.signal.aborted) setBusy(false); request.current = null; }
  }, [busy, pathId]);

  const refreshState = useCallback(async (signal: AbortSignal) => {
    const current = await getDiagnosticState(pathId, signal);
    if (!signal.aborted) setState(current);
    return current;
  }, [pathId]);

  const findNextLesson = useCallback(async (signal: AbortSignal) => {
    const path = await getLearningPath(pathId, signal).catch(() => undefined);
    const next = path && firstAvailableLesson(path);
    if (next) setTrialUrl(lessonUrl(pathId, next.id));
  }, [pathId]);

  useEffect(() => {
    const controller = new AbortController();
    async function restore() {
      setBusy(true); setError(""); setRetryOperation("restore");
      try {
        const current = await refreshState(controller.signal);
        if (controller.signal.aborted) return;
        if (current.status === "not_required") return;
        const selected = current.level ?? (levels.some(({ value }) => value === requestedLevel) ? requestedLevel as DiagnosticLevel : undefined);
        if (!selected) return;
        setLevel(selected);
        if (current.status === "decision_required") return;
        if (current.status === "completed") {
          await findNextLesson(controller.signal);
          return;
        }
        const activeLesson = await startDiagnostic(pathId, selected, controller.signal);
        if (!controller.signal.aborted) setLesson(activeLesson);
      } catch (cause) {
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Не удалось восстановить проверку.");
      } finally { if (!controller.signal.aborted) setBusy(false); }
    }
    void restore();
    return () => controller.abort();
  }, [pathId, requestedLevel, refreshState, findNextLesson]);

  const submission = lesson?.blocks.flatMap<LessonAnswer>((block) => {
    const value = answers[block.id];
    if (!value || ("text" in value && !value.text.trim())) return [];
    return [{ block_id: block.id, value }];
  }) ?? [];

  async function check() {
    if (!lesson || busy || submission.length !== 7) return;
    const controller = new AbortController(); request.current = controller;
    setBusy(true); setError(""); setRetryOperation("submit");
    try {
      const checked = await submitDiagnostic(pathId, lesson.id, submission, controller.signal);
      if (!controller.signal.aborted) setResult(checked);
      const updated = await refreshState(controller.signal);
      if (!controller.signal.aborted) { setState(updated); setRetryOperation(null); }
    } catch (cause) { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Не удалось проверить ответы."); }
    finally { if (!controller.signal.aborted) setBusy(false); request.current = null; }
  }

  async function finishLesson() {
    if (!lesson || busy || !result) return;
    const controller = new AbortController(); request.current = controller;
    setBusy(true); setError(""); setRetryOperation("complete");
    try {
      const completed = await completeDiagnostic(pathId, lesson.id, controller.signal);
      if (controller.signal.aborted) return;
      setResult(completed);
      const updated = await refreshState(controller.signal);
      setState(updated);
      if (updated.status !== "decision_required") {
        setLesson(undefined);
        setAnswers({});
        setResult(undefined);
      }
      if (updated.status === "completed" && updated.lesson_access) await findNextLesson(controller.signal);
      setRetryOperation(null);
    } catch (cause) { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Не удалось завершить диагностический урок."); }
    finally { if (!controller.signal.aborted) setBusy(false); request.current = null; }
  }

  async function chooseLevel(choice: DiagnosticChoiceLevel) {
    const decisionLessonId = lesson?.id ?? state?.decision_lesson_id;
    if (!decisionLessonId || busy) return;
    const selected = choice === "stay" ? level : choice;
    if (!selected || (selected !== "beginner" && !levels.some(({ value }) => value === selected))) return;
    const controller = new AbortController(); request.current = controller;
    setBusy(true); setError(""); setRetryOperation("choice"); lastChoice.current = choice;
    try {
      const response = await chooseDiagnosticLevel(pathId, decisionLessonId, choice, controller.signal);
      if (controller.signal.aborted) return;
      if (response.selected_level === "beginner" && response.path_id) {
        router.push(courseUrl(response.path_id));
        return;
      }
      if (response.selected_level === "stay") {
        const nextLevel = level;
        if (!nextLevel) throw new Error("Не удалось восстановить текущий уровень.");
        const nextState = await refreshState(controller.signal);
        setState(nextState);
        if (nextState.status === "completed" && nextState.lesson_access) {
          setLesson(undefined);
          setResult(undefined);
          setRetryOperation(null);
          await findNextLesson(controller.signal);
          return;
        }
        const nextLesson = await startDiagnostic(pathId, nextLevel, controller.signal);
        if (!controller.signal.aborted) {
          setLesson(nextLesson);
          setAnswers({});
          setResult(undefined);
          setRetryOperation(null);
        }
        return;
      }
      if ((response.selected_level === "easy" || response.selected_level === "normal") && response.path_id) {
        router.push(`${courseUrl(response.path_id)}/diagnostics?level=${response.selected_level}`);
        return;
      }
      throw new Error("Сервис не вернул связанный курс для выбранного уровня.");
    } catch (cause) { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Не удалось сохранить выбор уровня."); }
    finally { if (!controller.signal.aborted) setBusy(false); request.current = null; }
  }

  const allowed = state?.allowed_levels ?? [];
  const completedState = state?.status === "completed" || (state?.status === "not_required" && Boolean(trialUrl));
  const needsLevelChoice = state?.status === "decision_required" || result?.suggest_lower_level;

  return <main id="main" className="shell learning-shell diagnostic-screen">
    <Link href={courseUrl(pathId)} className="text-link learning-back">← Карта курса</Link>
    <header className="learning-banner"><p className="learning-kicker">Проверка знаний</p><h1>Проверим, с чего продолжить</h1><p>Три коротких урока по семь заданий. Ответ «Не знаю» тоже поможет подобрать подходящий темп.</p></header>
    {!lesson && !completedState && state?.status !== "decision_required" && !busy && !error && state?.status !== "in_progress" && state?.status !== "ready" && <section className="diagnostic-picker" aria-label="Выбор сложности"><h2>Выбери уровень проверки</h2><p>Обычные уроки откроются после диагностики. Начатый ранее курс останется доступен, если Backend не потребует проверку.</p><div className="diagnostic-levels">{levels.map((item) => <Button key={item.value} variant="secondary" disabled={busy} onClick={() => void begin(item.value)}>{item.name}</Button>)}</div></section>}
    {busy && <p role="status">{lesson ? "Сохраняем результат…" : "Восстанавливаем проверку и готовим задания…"}</p>}
    {error && <><Notice tone="error" title={error}><p>Введённые ответы остались на экране. Можно повторить тот же запрос.</p></Notice><Button className="learning-retry" variant="secondary" disabled={busy} onClick={() => { setError(""); if (retryOperation === "submit") void check(); else if (retryOperation === "complete") void finishLesson(); else if (retryOperation === "choice" && lastChoice.current) void chooseLevel(lastChoice.current); else if (retryOperation === "start" && level) void begin(level); else window.location.reload(); }}>Повторить</Button></>}
    {state?.status === "not_required" && !busy && <Notice title="Диагностика не требуется"><p>Можно продолжить обучение по карте курса.</p><Link className="text-link" href={courseUrl(pathId)}>Открыть карту курса</Link></Notice>}
    {!lesson && !completedState &&
      (state?.status === "in_progress" || state?.status === "ready") &&
      !needsLevelChoice && !busy && (
        <section className="diagnostic-picker">
          <h2>Продолжи проверку</h2>
          <p>Завершено уроков: {state.completed_lessons} из 3.</p>
          {level && <Button onClick={() => void begin(level)}>Продолжить диагностику</Button>}
        </section>
      )}
    {lesson && <form className="learning-exercise" onSubmit={(event) => { event.preventDefault(); void check(); }}>
      <p className="diagnostic-level-label">
        {level ? levelNames[level] : "Выбранный"} уровень · урок{" "}
        {result?.lesson_number ?? (state?.completed_lessons ?? 0) + 1} из 3 · 7 заданий
      </p>
      <LessonRenderer
        blocks={lesson.blocks}
        answers={answers}
        context={{ pathId, lessonId: lesson.id, diagnostic: true }}
        allowUnknown
        disabled={busy}
        feedback={result?.results.map((item) => ({
          ...item, feedback: item.is_correct ? "Верно" : "Есть ошибка", hint: null,
        }))}
        onAnswer={(id, value) => {
          setAnswers((current) => ({ ...current, [id]: value }));
          setResult(undefined);
          setError("");
        }}
      />
      {!result && <div className="learning-submit"><span>Ответов: {submission.length} из 7</span><Button type="submit" disabled={busy || submission.length !== 7}>Проверить ответы</Button></div>}
      {result && !needsLevelChoice && <div className="learning-result" role="status"><Notice title="Ответы проверены"><p>Ошибочных заданий: {result.incorrect_count} из 7.</p>{result.warning && <p>{result.warning}</p>}<p>Можно исправить ответы и проверить ещё раз. Первые ошибки сохраняются в результате диагностики.</p></Notice><div className="diagnostic-next"><Button variant="secondary" onClick={() => void check()} disabled={busy}>Проверить исправления</Button><Button onClick={() => void finishLesson()} disabled={busy}>Завершить диагностический урок</Button></div></div>}
    </form>}
    {needsLevelChoice && (
      <section className="diagnostic-decision" aria-labelledby="diagnostic-decision-title">
        <Notice title="Возможно, этот уровень пока сложноват">
          <p>{result?.warning ?? state?.warning ??
            "В двух уроках было много ошибок. Решение о смене уровня остаётся за тобой."}</p>
        </Notice>
        <h2 id="diagnostic-decision-title">Как продолжим?</h2>
        <p>Выбери один из вариантов, которые доступны для твоего результата.</p>
        <div className="diagnostic-next">
          {allowed.map((choice) => (
            <Button
              key={choice}
              variant="secondary"
              disabled={busy}
              onClick={() => void chooseLevel(choice)}
            >
              {choiceLabels[choice]}
            </Button>
          ))}
        </div>
        {allowed.length === 0 && <p role="status">Ждём список доступных вариантов от сервиса.</p>}
      </section>
    )}
    {completedState && <section className="diagnostic-complete"><Notice title="Проверка знаний пройдена"><p>Теперь можно переходить к урокам курса.</p></Notice>{trialUrl && <Link className="button button-primary" href={trialUrl}>Перейти к первому доступному уроку</Link>}<Link className="text-link" href={courseUrl(pathId)}>Открыть карту курса</Link></section>}
    {lesson && state?.status === "in_progress" && result && !needsLevelChoice && <p className="diagnostic-progress-note">После завершения этого урока сервис покажет следующий шаг диагностики.</p>}
  </main>;
}
