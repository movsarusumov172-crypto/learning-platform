import { useEffect, useState, type ReactNode } from "react";
import { getDiagnosticState, type DiagnosticState } from "../api/diagnostics";
import { errorText } from "../api/http";
import type { LearningPath } from "../api/types";
import { DiagnosticScreen } from "../screens/DiagnosticScreen";
import { ErrorBanner } from "./common";

type AccessProps = {
  path: LearningPath;
  onPathChange: (path: LearningPath) => void;
  onDiagnosticView: (pathId: string | null) => void;
  children: ReactNode;
};

export function CourseAccess({ path, onPathChange, onDiagnosticView, children }: AccessProps) {
  const [state, setState] = useState<DiagnosticState | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    getDiagnosticState(path.id)
      .then((current) => {
        if (!cancelled) setState(current);
      })
      .catch((cause: unknown) => {
        if (!cancelled) setError(errorText(cause));
      });
    return () => { cancelled = true; };
  }, [path.id, attempt]);

  const showingDiagnostic = state?.lesson_access === false && !error;
  useEffect(() => {
    if (!showingDiagnostic) return;
    onDiagnosticView(path.id);
    return () => onDiagnosticView(null);
  }, [showingDiagnostic, onDiagnosticView, path.id]);

  if (error) {
    return (
      <>
        <ErrorBanner text={error} onClose={() => setError("")} />
        <button className="outline" onClick={() => {
          setError("");
          setAttempt((current) => current + 1);
        }}>
          Повторить загрузку
        </button>
      </>
    );
  }
  if (!state) return <p role="status">Проверяем доступ к курсу…</p>;
  if (state.lesson_access) return children;
  return (
    <DiagnosticScreen
      path={path}
      state={state}
      onStateChange={setState}
      onPathChange={onPathChange}
    />
  );
}
