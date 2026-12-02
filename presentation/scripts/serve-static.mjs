// Serves the built `out/` folder without internet access.
// A static Next export cannot be opened by double-clicking index.html: asset paths are absolute.
import { createReadStream } from "node:fs";
import { stat } from "node:fs/promises";
import { createServer } from "node:http";
import { extname, join, normalize, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const DEFAULT_PORT = 4173;
const HOST = "127.0.0.1";
const ROOT = resolve(fileURLToPath(new URL("../out", import.meta.url)));

const CONTENT_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".webp": "image/webp",
  ".ico": "image/x-icon",
  ".mp4": "video/mp4",
  ".webm": "video/webm",
  ".woff2": "font/woff2",
};

function readPort() {
  const rawPort = process.env.PORT ?? String(DEFAULT_PORT);
  const port = Number.parseInt(rawPort, 10);
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error(`Переменная PORT должна быть числом от 1 до 65535, получено «${rawPort}»`);
  }
  return port;
}

/** Codes that only mean «there is no such file»; any other stat error is a real failure. */
const MISSING_FILE_CODES = new Set(["ENOENT", "ENOTDIR"]);

/** Returns a file path inside ROOT, or null when the request tries to leave it. */
function resolveRequestPath(decodedPath) {
  const candidate = normalize(join(ROOT, decodedPath));
  const isInsideRoot = candidate === ROOT || candidate.startsWith(ROOT + sep);
  return isInsideRoot ? candidate : null;
}

/** Returns the decoded path, or null for a malformed escape such as `%E0%A4%A`. */
function decodeRequestPath(requestUrl) {
  const { pathname } = new URL(requestUrl, `http://${HOST}`);
  try {
    return decodeURIComponent(pathname);
  } catch (error) {
    if (error instanceof URIError) return null;
    throw error;
  }
}

async function findFile(path) {
  let info;
  try {
    info = await stat(path);
  } catch (error) {
    if (MISSING_FILE_CODES.has(error.code)) return null;
    throw error;
  }
  if (info.isFile()) return path;
  if (info.isDirectory()) return findFile(join(path, "index.html"));
  return null;
}

async function handleRequest(request, response) {
  const decodedPath = decodeRequestPath(request.url ?? "/");
  if (decodedPath === null) {
    response.writeHead(400, { "Content-Type": "text/plain; charset=utf-8" }).end("Bad request");
    return;
  }

  const requestedPath = resolveRequestPath(decodedPath);
  const filePath = requestedPath && (await findFile(requestedPath));
  const servedPath = filePath ?? join(ROOT, "404.html");
  const statusCode = filePath ? 200 : 404;
  const contentType = CONTENT_TYPES[extname(servedPath)] ?? "application/octet-stream";

  response.writeHead(statusCode, { "Content-Type": contentType });
  createReadStream(servedPath)
    .on("error", (error) => {
      console.error(`Не удалось отдать файл ${servedPath}: ${error.message}`);
      response.destroy(error);
    })
    .pipe(response);
}

const rootInfo = await stat(ROOT).catch(() => null);
if (!rootInfo?.isDirectory()) {
  console.error(`Папка сборки ${ROOT} не найдена. Сначала выполните npm run build.`);
  process.exit(1);
}

const port = readPort();
createServer((request, response) => {
  handleRequest(request, response).catch((error) => {
    console.error(`Ошибка при обработке ${request.url}: ${error.message}`);
    response.writeHead(500).end();
  });
}).listen(port, HOST, () => {
  console.log(`Презентация: http://${HOST}:${port}/`);
});
