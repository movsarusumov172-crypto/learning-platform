import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type { IncomingMessage, ServerResponse } from "node:http";

// The backend checks the request origin and keeps the guest cookie on /api/v1, so the API must
// be served from the page's own origin: this proxy does that in development and in preview.
const backend = process.env.LEARNING_API_ORIGIN ?? "http://127.0.0.1:8000";
const proxy = { "/api/v1": { target: backend } };

// Reuse the repository's pinned, local runtime; the learner's code never runs in Backend.
const RUNTIME_TYPES: Record<string, string> = {
  "pyodide.mjs": "text/javascript",
  "pyodide.asm.mjs": "text/javascript",
  "pyodide.asm.wasm": "application/wasm",
  "pyodide-lock.json": "application/json",
  "python_stdlib.zip": "application/zip",
};
function runtimeFile(filename: string): Buffer {
  const url = new URL(`../frontend/public/python-runtime/${filename}`, import.meta.url);
  return readFileSync(fileURLToPath(url));
}

function serveRuntime(request: IncomingMessage, response: ServerResponse, next: () => void) {
  const filename = request.url?.split("?")[0].slice(1);
  if (!filename || !Object.hasOwn(RUNTIME_TYPES, filename)) return next();
  response.setHeader("Content-Type", RUNTIME_TYPES[filename]);
  // The sandbox has an opaque origin; only these public interpreter assets permit CORS.
  response.setHeader("Access-Control-Allow-Origin", "*");
  response.end(runtimeFile(filename));
}

export default defineConfig({
  // Discover the lazy editor dependencies at startup so the first editor open does not reload the lesson.
  optimizeDeps: {
    include: [
      "codemirror", "@codemirror/commands", "@codemirror/lang-python", "@codemirror/language",
      "@codemirror/state", "@codemirror/theme-one-dark", "@codemirror/view",
    ],
  },
  plugins: [react(), {
    name: "local-python-runtime",
    configureServer(server) {
      server.middlewares.use("/python-runtime", serveRuntime);
    },
    configurePreviewServer(server) {
      server.middlewares.use("/python-runtime", serveRuntime);
    },
    generateBundle() {
      for (const filename of Object.keys(RUNTIME_TYPES)) {
        this.emitFile({
          type: "asset", fileName: `python-runtime/${filename}`, source: runtimeFile(filename),
        });
      }
    },
  }],
  server: { proxy },
  preview: { proxy },
});
