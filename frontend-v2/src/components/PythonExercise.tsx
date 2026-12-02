import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { errorText } from "../api/http";
import type { AnswerValue, BlockResult } from "../api/types";
import { checkExercise, getWorkspace, type ExerciseAddress } from "../api/workspaces";
import { PythonRunner } from "./PythonRunner";

const PythonEditor = lazy(() => import("./PythonEditor"));

type ExerciseProps = {
  address: ExerciseAddress;
  prompt: string;
  value: AnswerValue | undefined;
  disabled: boolean;
  onAnswer: (value: AnswerValue) => void;
};

export function PythonExercise({ address, prompt, value, disabled, onAnswer }: ExerciseProps) {
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [checking, setChecking] = useState(false);
  const [result, setResult] = useState<BlockResult | null>(null);
  const [initialStdin, setInitialStdin] = useState("");
  const [workspaceLoaded, setWorkspaceLoaded] = useState(false);
  const latest = useRef({ value, onAnswer });
  useEffect(() => { latest.current = { value, onAnswer }; }, [value, onAnswer]);
  const { pathId, lessonId, blockId, diagnostic } = address;
  const code = value && "text" in value ? value.text : "";

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getWorkspace({ pathId, lessonId, blockId, diagnostic })
      .then((workspace) => {
        if (cancelled) return;
        setWorkspaceLoaded(true);
        setInitialStdin(workspace.widget.stdin);
        if (latest.current.value) return;
        latest.current.onAnswer(workspace.answer ?? { text: workspace.widget.starter_code });
        setResult(workspace.result);
      })
      .catch((cause: unknown) => { if (!cancelled) setError(errorText(cause)); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [pathId, lessonId, blockId, diagnostic, attempt]);

  async function check() {
    setChecking(true);
    setError("");
    try {
      setResult(await checkExercise(address, code));
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setChecking(false);
    }
  }

  return (
    <div className="python-exercise">
      <p className="python-prompt">{prompt}</p>
      <div className="python-editor-shell">
        <div className="python-editor-bar"><span>main.py</span><span>Python</span></div>
        <Suspense fallback={<p className="python-editor-mount" role="status">Загружаем редактор…</p>}>
          <PythonEditor
            label={prompt}
            value={code}
            disabled={disabled || loading || checking}
            onChange={(source) => {
              setResult(null);
              onAnswer({ text: source });
            }}
          />
        </Suspense>
      </div>
      {loading && <p role="status">Загружаем исходный код…</p>}
      {error && <p role="alert">{error}</p>}
      {error && !workspaceLoaded && <button className="outline" onClick={() => {
        setError("");
        setAttempt((current) => current + 1);
      }}>Повторить загрузку кода</button>}
      {!loading && workspaceLoaded && (
        <PythonRunner code={code} disabled={disabled || checking} initialStdin={initialStdin} />
      )}
      <button
        className="outline"
        disabled={disabled || loading || checking || !code.trim()}
        onClick={() => void check()}
      >
        {checking ? "Проверяем задание…" : "Проверить задание"}
      </button>
      {result && <p role="status">{result.is_correct ? "Задание зачтено." : result.feedback}</p>}
      <small>Запуск кода не засчитывает ответ. Для оценки нажми «Проверить задание».</small>
    </div>
  );
}
