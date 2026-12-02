"use client";

import { useEffect, useRef, useState } from "react";
import { Play, RotateCcw, Square, Terminal } from "lucide-react";
import { PythonEditor } from "@/components/lesson/python-editor";
import { Button, Notice } from "@/components/ui";
import type { AnswerValue } from "@/lib/lesson-content";
import type { BlockResult } from "@/lib/learning-api";
import {
  checkExercise, getWorkspace, type ExerciseContext, type WorkspaceState,
} from "@/lib/workspace-api";
import {
  PYTHON_LOAD_LIMIT_MS, PYTHON_OUTPUT_LIMIT, PYTHON_RUN_LIMIT_MS, sandboxDocument,
} from "@/lib/python-sandbox";
import "./python-practice.css";

type Run = { document: string; code: string; stdin: string };

export function PythonPractice({
  id, prompt, value, disabled = false, context, onChange, onPassed,
}: {
  id: string;
  prompt: string;
  value?: AnswerValue;
  disabled?: boolean;
  context: ExerciseContext;
  onChange: (value: AnswerValue) => void;
  onPassed?: (id: string) => void;
}) {
  const [workspace, setWorkspace] = useState<WorkspaceState>();
  const [loading, setLoading] = useState(true);
  const [reload, setReload] = useState(0);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState<BlockResult>();
  const [checking, setChecking] = useState(false);
  const [stdin, setStdin] = useState("");
  const [output, setOutput] = useState("");
  const [runStatus, setRunStatus] = useState("Готов к запуску");
  const [run, setRun] = useState<Run>();
  const frame = useRef<HTMLIFrameElement>(null);
  const pending = useRef<AbortController | null>(null);
  const latestValue = useRef(value);
  const change = useRef(onChange);
  const source = value && "text" in value ? value.text : "";

  useEffect(() => { latestValue.current = value; change.current = onChange; }, [value, onChange]);
  useEffect(() => () => pending.current?.abort(), []);
  useEffect(() => {
    const request = new AbortController();
    getWorkspace(context, id, request.signal).then((state) => {
      if (request.signal.aborted) return;
      setWorkspace(state);
      setStdin(state.widget.stdin);
      if (!latestValue.current) {
        change.current(state.answer ?? { text: state.widget.starter_code });
        setFeedback(state.result ?? undefined);
      }
    }).catch((cause: unknown) => {
      if (!request.signal.aborted) {
        setError(cause instanceof Error ? cause.message : "Не удалось подготовить редактор.");
      }
    }).finally(() => { if (!request.signal.aborted) setLoading(false); });
    return () => request.abort();
    // The address identifies the saved exercise; answer edits must not refetch its starter.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [context.pathId, context.lessonId, context.diagnostic, id, reload]);

  useEffect(() => {
    if (!run) return;
    const finish = (status: string) => {
      frame.current?.contentWindow?.postMessage({ type: "stop" }, "*");
      setRunStatus(status);
      setRun(undefined);
    };
    let timer = window.setTimeout(
      () => finish("Python не загрузился за 45 секунд. Попробуй запустить ещё раз."),
      PYTHON_LOAD_LIMIT_MS,
    );
    function receive(event: MessageEvent<unknown>) {
      if (event.source !== frame.current?.contentWindow || event.origin !== "null") return;
      if (!event.data || typeof event.data !== "object" || !("type" in event.data)) return;
      const message = event.data;
      if (message.type === "frame-ready") {
        frame.current?.contentWindow?.postMessage({ type: "run", ...run }, "*");
      } else if (message.type === "ready") {
        window.clearTimeout(timer);
        setRunStatus("Выполняется…");
        timer = window.setTimeout(() => finish("Остановлено: превышен лимит 5 секунд."),
          PYTHON_RUN_LIMIT_MS);
      } else if (message.type === "output" && "text" in message &&
        typeof message.text === "string") {
        const text = message.text;
        setOutput((current) => (current + text).slice(0, PYTHON_OUTPUT_LIMIT));
      } else if (message.type === "done") {
        window.clearTimeout(timer);
        finish("Программа завершена");
      } else if (message.type === "failure" && "text" in message &&
        typeof message.text === "string") {
        const text = message.text;
        window.clearTimeout(timer);
        setOutput((current) => (current + text).slice(0, PYTHON_OUTPUT_LIMIT));
        finish("Ошибка Python");
      }
    }
    window.addEventListener("message", receive);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("message", receive);
    };
  }, [run]);

  async function check() {
    if (!source.trim() || checking || disabled) return;
    const request = new AbortController();
    pending.current = request;
    setChecking(true);
    setError("");
    try {
      const result = await checkExercise(context, id, source, request.signal);
      if (request.signal.aborted) return;
      setFeedback(result);
      if (result.is_correct) onPassed?.(id);
    } catch (cause) {
      if (!request.signal.aborted) {
        setError(cause instanceof Error ? cause.message : "Не удалось проверить задание.");
      }
    } finally {
      if (!request.signal.aborted) setChecking(false);
      pending.current = null;
    }
  }

  function edit(text: string) {
    onChange({ text });
    setFeedback(undefined);
    setError("");
  }

  function stop() {
    frame.current?.contentWindow?.postMessage({ type: "stop" }, "*");
    setRun(undefined);
    setRunStatus("Выполнение остановлено");
  }

  return (
    <div className="python-practice">
      <p className="field-label">{prompt}</p>
      <p className="field-help">
        Исправь или напиши код. «Запустить» покажет результат, «Проверить задание» оценит решение.
        Объяснения к коду можно записать в комментариях через #.
      </p>
      {loading && <p role="status">Подготавливаем редактор…</p>}
      {error && <Notice tone="error" title={error} />}
      {!workspace && !loading && (
        <Button variant="secondary" onClick={() => {
          setLoading(true);
          setError("");
          setReload((count) => count + 1);
        }}>
          Загрузить редактор ещё раз
        </Button>
      )}
      <div className="python-workspace">
        <div className="python-filebar">
          <span>main.py</span>
          <span>Python</span>
        </div>
        <PythonEditor
          label={prompt}
          value={source}
          disabled={disabled || loading || checking || Boolean(run)}
          onChange={edit}
        />
        <div className="python-toolbar">
          {run ? (
            <Button variant="secondary" onClick={stop}>
              <Square aria-hidden="true" /> Остановить
            </Button>
          ) : (
            <Button
              disabled={disabled || loading || checking || !source.trim()}
              onClick={() => {
                setOutput("");
                setRunStatus("Загружаем Python…");
                setRun({ code: source, stdin, document: sandboxDocument(window.location.origin) });
              }}
            >
              <Play aria-hidden="true" /> Запустить
            </Button>
          )}
          <Button
            variant="secondary"
            disabled={disabled || loading || checking || Boolean(run) || !source.trim()}
            onClick={() => void check()}
          >
            {checking ? "Проверяем задание…" : "Проверить задание"}
          </Button>
          <Button
            variant="ghost"
            aria-label="Вернуть исходный код"
            disabled={disabled || !workspace || checking || Boolean(run)}
            onClick={() => { if (workspace) edit(workspace.widget.starter_code); }}
          >
            <RotateCcw aria-hidden="true" /> Исходный код
          </Button>
        </div>
        <details className="python-input">
          <summary>Входные данные для input()</summary>
          <label htmlFor={`${id}-stdin`}>По одному значению на строку</label>
          <textarea
            id={`${id}-stdin`}
            value={stdin}
            maxLength={10000}
            disabled={disabled || Boolean(run)}
            rows={3}
            onChange={(event) => setStdin(event.target.value)}
          />
        </details>
        <div className="python-terminal" aria-label="Терминал Python">
          <div className="python-terminal-heading">
            <span><Terminal aria-hidden="true" /> Вывод программы</span>
            <span role="status">{runStatus}</span>
          </div>
          <pre aria-live="polite">{output || (runStatus === "Программа завершена"
            ? "Программа завершилась без вывода."
            : "Здесь появятся вывод программы и ошибки.")}</pre>
        </div>
      </div>
      {feedback && (
        <div className="lesson-feedback" data-correct={feedback.is_correct}>
          <p>{feedback.is_correct
            ? "Задание зачтено"
            : "Пока неверно. Исправь код и проверь снова."}</p>
          {feedback.hint && <p>{feedback.hint}</p>}
        </div>
      )}
      <p className="python-runtime-note">
        Запуск выполняется в изолированной среде браузера, до 5 секунд.
        Он не засчитывает задание автоматически. Для input() укажи входные данные выше.
      </p>
      {run && (
        <iframe
          ref={frame}
          title="Изолированное выполнение Python"
          sandbox="allow-scripts"
          srcDoc={run.document}
          hidden
          onLoad={() => frame.current?.contentWindow?.postMessage({ type: "run", ...run }, "*")}
        />
      )}
    </div>
  );
}
