export const PYTHON_RUN_LIMIT_MS = 5000;
export const PYTHON_LOAD_LIMIT_MS = 45000;
export const PYTHON_OUTPUT_LIMIT = 16000;

// This fixed program is application code. Learner source is sent later as message data.
const workerSource = `
let started = false;
self.onmessage = async ({ data }) => {
  if (started || !data || typeof data.code !== 'string' || typeof data.stdin !== 'string') return;
  started = true;
  let outputLength = 0;
  const output = (text) => {
    const remaining = ${PYTHON_OUTPUT_LIMIT} - outputLength;
    if (remaining <= 0) return;
    const chunk = String(text).slice(0, remaining);
    outputLength += chunk.length;
    self.postMessage({ type: 'output', text: chunk + '\\n' });
  };
  try {
    const { loadPyodide } = await import(RUNTIME_URL + 'pyodide.mjs');
    const python = await loadPyodide({ indexURL: RUNTIME_URL });
    const lines = data.stdin ? data.stdin.split('\\n') : [];
    python.setStdin({ stdin: () => lines.shift() });
    python.setStdout({ batched: output });
    python.setStderr({ batched: output });
    self.postMessage({ type: 'ready' });
    await python.runPythonAsync(data.code);
    self.postMessage({ type: 'done' });
  } catch (error) {
    self.postMessage({ type: 'failure', text: String(error).slice(0, ${PYTHON_OUTPUT_LIMIT}) });
  }
};`;

const frameSource = `
let worker;
let accepted = false;
addEventListener('message', ({ source, data }) => {
  if (source !== parent || !data || typeof data !== 'object') return;
  if (data.type === 'stop') { worker?.terminate(); return; }
  if (accepted || data.type !== 'run' || typeof data.code !== 'string') return;
  accepted = true;
  const runtime = new URL('/python-runtime/', document.baseURI).href;
  const program = 'const RUNTIME_URL = ' + JSON.stringify(runtime) + ';\\n' + WORKER_SOURCE;
  const url = URL.createObjectURL(new Blob([program], { type: 'text/javascript' }));
  // Chromium cannot start a blob module worker from an opaque iframe.
  // A classic bootstrap can still load the ESM interpreter through dynamic import().
  worker = new Worker(url);
  worker.onmessage = ({ data: result }) => {
    URL.revokeObjectURL(url);
    parent.postMessage(result, '*');
  };
  worker.onerror = (error) => {
    URL.revokeObjectURL(url);
    parent.postMessage({
      type: 'failure', text: error.message || 'Не удалось запустить Python.'
    }, '*');
  };
  worker.postMessage({ code: data.code, stdin: data.stdin });
});
parent.postMessage({ type: 'frame-ready' }, '*');`;

export function sandboxDocument(origin: string): string {
  const runtime = `${origin}/python-runtime/`;
  const policy = `default-src 'none'; ` +
    `script-src 'unsafe-inline' 'wasm-unsafe-eval' blob: ${runtime}; ` +
    `worker-src blob:; connect-src ${runtime}; base-uri ${origin}; form-action 'none'`;
  const script = `const WORKER_SOURCE = ${JSON.stringify(workerSource)};\n${frameSource}`;
  return `<!doctype html><meta http-equiv="Content-Security-Policy" content="${policy}">` +
    `<base href="${origin}/"><script>${script}</script>`;
}
