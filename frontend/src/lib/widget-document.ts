/**
 * Builds the sandboxed document for an AI-generated lesson widget.
 *
 * The iframe runs with sandbox="allow-scripts" and without allow-same-origin, so the widget
 * gets an opaque origin: no access to the lesson page, its cookies or storage. The CSP below
 * blocks network requests from this document. A navigation of the frame would leave this CSP
 * behind, so the lesson page forbids it with `frame-src 'none'` (see next.config.ts).
 * Model markup is only ever placed inside <body>, after the policy, so it cannot weaken it.
 */

export const WIDGET_MESSAGE_SOURCE = "lesson-widget";
export const MIN_WIDGET_HEIGHT = 160;
export const MAX_WIDGET_HEIGHT = 560;

export type WidgetStatus = "ready" | "error";

export const WIDGET_CONTENT_SECURITY_POLICY = [
  "default-src 'none'",
  "script-src 'unsafe-inline'",
  "style-src 'unsafe-inline'",
  "img-src data:",
  "font-src data:",
  // form-action and base-uri do not fall back to default-src.
  "form-action 'none'",
  "base-uri 'none'",
].join("; ");

const BASE_STYLES = `
  :root {
    color-scheme: light;
    font-family: system-ui, sans-serif;
    color: #1d2138;
  }

  body {
    margin: 0;
    padding: 12px;

    overflow-wrap: anywhere;
  }
`;

// Reports to the lesson page whether the widget started; the page cannot read anything else.
const STATUS_BRIDGE = `
  (() => {
    const report = (status) =>
      parent.postMessage({ source: "${WIDGET_MESSAGE_SOURCE}", status }, "*");
    window.addEventListener("error", () => report("error"));
    window.addEventListener("load", () => report("ready"));
  })();
`;

export function buildWidgetDocument(widgetHtml: string): string {
  return [
    "<!doctype html>",
    '<html lang="ru">',
    "<head>",
    '<meta charset="utf-8">',
    `<meta http-equiv="Content-Security-Policy" content="${WIDGET_CONTENT_SECURITY_POLICY}">`,
    '<meta name="viewport" content="width=device-width, initial-scale=1">',
    `<style>${BASE_STYLES}</style>`,
    `<script>${STATUS_BRIDGE}</script>`,
    "</head>",
    `<body>${widgetHtml}</body>`,
    "</html>",
  ].join("\n");
}

export function clampWidgetHeight(height: number): number {
  return Math.min(MAX_WIDGET_HEIGHT, Math.max(MIN_WIDGET_HEIGHT, Math.round(height)));
}

export function readWidgetStatus(data: unknown): WidgetStatus | null {
  const isMessage =
    typeof data === "object" && data !== null && "source" in data && "status" in data;
  if (!isMessage || data.source !== WIDGET_MESSAGE_SOURCE) return null;
  return data.status === "ready" || data.status === "error" ? data.status : null;
}
