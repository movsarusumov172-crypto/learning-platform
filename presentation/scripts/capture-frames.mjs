// Saves a screenshot of every step of every scene into `frames/`.
// Used to review the visuals and as the static backup of the talk.
// Needs a running static server: `npm run build`, then `npm run serve` in another terminal.
import { mkdir, rm } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const BASE_URL = process.env.PRESENTATION_URL ?? "http://127.0.0.1:4173/";
const OUTPUT_DIR = new URL("../frames/", import.meta.url);
const VIEWPORT = { width: 1920, height: 1080 };
/** Longest step animation in the talk, plus a margin. */
const STEP_SETTLE_MS = 4500;
const MAX_STEPS = 200;

await rm(OUTPUT_DIR, { recursive: true, force: true });
await mkdir(OUTPUT_DIR, { recursive: true });

const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL });
try {
  const page = await browser.newPage({ viewport: VIEWPORT });
  await page.goto(BASE_URL);
  await page.locator("main section").first().waitFor();

  let previousHash = null;
  for (let frameIndex = 1; frameIndex <= MAX_STEPS; frameIndex += 1) {
    await page.waitForTimeout(STEP_SETTLE_MS);
    const hash = await page.evaluate(() => window.location.hash || "#start");
    if (hash === previousHash) break;

    const name = `${String(frameIndex).padStart(2, "0")}-${hash.slice(1).replace("/", "-")}.png`;
    await page.screenshot({ path: fileURLToPath(new URL(name, OUTPUT_DIR)) });
    console.log(`Сохранён кадр ${name}`);

    previousHash = hash;
    await page.keyboard.press("ArrowRight");
  }
} finally {
  await browser.close();
}
