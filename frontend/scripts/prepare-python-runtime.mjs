import { copyFile, mkdir } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";

const require = createRequire(import.meta.url);
const source = dirname(require.resolve("pyodide"));
const destination = new URL("../public/python-runtime/", import.meta.url);
const files = [
  "pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json",
];

await mkdir(destination, { recursive: true });
await Promise.all(files.map((file) => copyFile(join(source, file), new URL(file, destination))));
console.log(`Prepared ${files.length} local Python runtime files in public/python-runtime/`);
