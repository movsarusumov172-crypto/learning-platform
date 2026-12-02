"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { RotateCcw, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui";
import type { BlockContent } from "@/lib/lesson-content";
import {
  buildWidgetDocument,
  clampWidgetHeight,
  readWidgetStatus,
} from "@/lib/widget-document";

// A widget that has not reported "ready" by then is treated as failed.
const WIDGET_START_TIMEOUT_MS = 5000;

type WidgetState = "starting" | "ready" | "failed" | "broken";

export function WidgetBlock({ content }: { content: BlockContent["widget"] }) {
  const frameRef = useRef<HTMLIFrameElement>(null);
  const [runCount, setRunCount] = useState(0);
  const [state, setState] = useState<WidgetState>("starting");
  const widgetDocument = useMemo(() => buildWidgetDocument(content.html), [content.html]);
  const height = clampWidgetHeight(content.height);
  // The block ID comes from the model and may contain spaces, which break IDREF lists.
  const descriptionId = useId();

  useEffect(() => {
    function handleMessage(event: MessageEvent) {
      // The sandboxed frame has an opaque origin ("null"), so it is identified by its window.
      if (!frameRef.current || event.source !== frameRef.current.contentWindow) return;
      const status = readWidgetStatus(event.data);
      if (status === "ready")
        setState((current) => (current === "starting" ? "ready" : current));
      if (status === "error")
        setState((current) => (current === "starting" ? "failed" : "broken"));
    }
    window.addEventListener("message", handleMessage);
    const timer = window.setTimeout(
      () => setState((current) => (current === "starting" ? "failed" : current)),
      WIDGET_START_TIMEOUT_MS,
    );
    return () => {
      window.removeEventListener("message", handleMessage);
      window.clearTimeout(timer);
    };
  }, [runCount]);

  function restart() {
    setState("starting");
    setRunCount((count) => count + 1);
  }

  return (
    <figure className="lesson-widget">
      <figcaption className="lesson-widget-header">
        <span className="lesson-widget-title">{content.title}</span>
        <Button variant="secondary" onClick={restart}>
          <RotateCcw aria-hidden="true" />
          Перезапустить
        </Button>
      </figcaption>
      {state === "failed" ? (
        <div className="lesson-widget-fallback" role="alert" style={{ minHeight: height }}>
          <TriangleAlert aria-hidden="true" />
          <p>Интерактивный пример не запустился. Попробуй перезапустить его.</p>
        </div>
      ) : (
        <iframe
          key={runCount}
          ref={frameRef}
          className="lesson-widget-frame"
          title={content.title}
          sandbox="allow-scripts"
          referrerPolicy="no-referrer"
          srcDoc={widgetDocument}
          style={{ height }}
          aria-describedby={descriptionId}
        />
      )}
      {state === "broken" && (
        <p className="lesson-widget-warning" role="status">
          В примере произошла ошибка. Если он перестал реагировать, перезапусти его.
        </p>
      )}
      <p id={descriptionId} className="lesson-widget-description">
        {content.description}
      </p>
    </figure>
  );
}
