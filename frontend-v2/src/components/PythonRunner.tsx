import { useEffect, useRef, useState } from "react";
import {
  PYTHON_LOAD_LIMIT_MS,
  PYTHON_OUTPUT_LIMIT,
  PYTHON_RUN_LIMIT_MS,
  sandboxDocument,
} from "../python-sandbox";

type Run = { code: string; stdin: string; document: string };

type RunnerProps = { code: string; disabled: boolean; initialStdin: string };

export function PythonRunner({ code, disabled, initialStdin }: RunnerProps) {
  const [stdin, setStdin] = useState(initialStdin);
  const [output, setOutput] = useState("");
  const [status, setStatus] = useState("");
  const [run, setRun] = useState<Run | null>(null);
  const frame = useRef<HTMLIFrameElement>(null);

  useEffect(() => {
    if (!run) return;
    const stop = (message: string) => {
      frame.current?.contentWindow?.postMessage({ type: "stop" }, "*");
      setStatus(message);
      setRun(null);
    };
    let timer = window.setTimeout(
      () => stop("Python не загрузился за 45 секунд. Попробуй снова."), PYTHON_LOAD_LIMIT_MS,
    );
    function receive(event: MessageEvent<unknown>) {
      if (event.source !== frame.current?.contentWindow || event.origin !== "null") return;
      if (!event.data || typeof event.data !== "object" || !("type" in event.data)) return;
      const message = event.data;
      if (message.type === "frame-ready") {
        frame.current?.contentWindow?.postMessage({ type: "run", ...run }, "*");
      } else if (message.type === "ready") {
        window.clearTimeout(timer);
        setStatus("Выполняется…");
        timer = window.setTimeout(() => stop("Остановлено: лимит 5 секунд."), PYTHON_RUN_LIMIT_MS);
      } else if (message.type === "output" && "text" in message &&
          typeof message.text === "string") {
        const text = message.text;
        setOutput((current) => (current + text).slice(0, PYTHON_OUTPUT_LIMIT));
      } else if (message.type === "done") {
        window.clearTimeout(timer);
        stop("Программа завершена");
      } else if (message.type === "failure" && "text" in message &&
          typeof message.text === "string") {
        const text = message.text;
        setOutput((current) => (current + text).slice(0, PYTHON_OUTPUT_LIMIT));
        window.clearTimeout(timer);
        stop("Ошибка Python");
      }
    }
    window.addEventListener("message", receive);
    return () => {
      frame.current?.contentWindow?.postMessage({ type: "stop" }, "*");
      window.clearTimeout(timer);
      window.removeEventListener("message", receive);
    };
  }, [run]);

  return (
    <div className="python-runner">
      <label>
        Входные строки для input()
        <textarea
          value={stdin}
          maxLength={10000}
          disabled={run !== null}
          onChange={(event) => setStdin(event.target.value)}
        />
      </label>
      <button
        className="outline"
        disabled={disabled || !code.trim() || run !== null}
        onClick={() => {
          setOutput("");
          setStatus("Загружаем Python…");
          setRun({ code, stdin, document: sandboxDocument(window.location.origin) });
        }}
      >
        Запустить Python
      </button>
      {run && <button className="outline" onClick={() => {
        frame.current?.contentWindow?.postMessage({ type: "stop" }, "*");
        setRun(null);
        setStatus("Остановлено");
      }}>Остановить</button>}
      {status && <p role="status">{status}</p>}
      {output && <pre className="python-output">{output}</pre>}
      {run && (
        <iframe
          ref={frame}
          title="Изолированный запуск Python"
          sandbox="allow-scripts"
          srcDoc={run.document}
          hidden
        />
      )}
    </div>
  );
}
