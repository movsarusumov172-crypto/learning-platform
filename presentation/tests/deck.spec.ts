import { expect, test, type Page } from "@playwright/test";
import { scenes } from "../src/content/presentation";
import { prepareScenes, stepsOf } from "../src/content/scene-steps";
import { ICON_NAMES } from "../src/icons/icon-names";

// Expectations come from the content file, so editing the talk does not break the tests.
const deckScenes = prepareScenes(scenes);
const [firstScene, secondScene] = deckScenes;
const lastScene = deckScenes[deckScenes.length - 1];
const firstSceneStepCount = stepsOf(firstScene).length;

const LOCAL_HOSTS = new Set(["127.0.0.1", "localhost"]);

function hashPattern(sceneId: string, oneBasedStep: number): RegExp {
  return new RegExp(`#${sceneId}/${oneBasedStep}$`);
}

/** Collects every request that would need the internet. */
function trackExternalRequests(page: Page): string[] {
  const externalRequests: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    const isLocal = LOCAL_HOSTS.has(url.hostname) || url.protocol === "data:";
    if (!isLocal) externalRequests.push(request.url());
  });
  return externalRequests;
}

async function openDeck(page: Page, hash = "") {
  await page.goto(`/${hash}`);
  await expect(page.getByRole("main").locator("section").first()).toBeVisible();
}

test.beforeAll(() => {
  expect(deckScenes.length, "для тестов нужны хотя бы две сцены").toBeGreaterThan(1);
});

test("opens on the first scene without any request to the internet", async ({ page }) => {
  const externalRequests = trackExternalRequests(page);
  await openDeck(page);

  await expect(page.getByRole("region", { name: firstScene.title })).toBeVisible();
  await page.waitForLoadState("networkidle");
  expect(externalRequests).toEqual([]);
});

test("every scene opens by its address without errors", async ({ page }) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));

  for (const scene of deckScenes) {
    const lastStep = stepsOf(scene).length;
    await openDeck(page, `#${scene.id}/${lastStep}`);
    await expect(page.getByRole("region", { name: scene.title })).toBeVisible();
  }
  expect(pageErrors).toEqual([]);
});

test("arrows, space and clicker keys walk through steps and scenes", async ({ page }) => {
  await openDeck(page);

  for (let stepIndex = 1; stepIndex < firstSceneStepCount; stepIndex += 1) {
    await page.keyboard.press(stepIndex % 2 === 0 ? "Space" : "ArrowRight");
    await expect(page).toHaveURL(hashPattern(firstScene.id, stepIndex + 1));
  }
  await page.keyboard.press("PageDown");
  await expect(page).toHaveURL(hashPattern(secondScene.id, 1));
  await expect(page.getByRole("region", { name: secondScene.title })).toBeVisible();

  // Going back into a scene lands on its last step.
  await page.keyboard.press("ArrowLeft");
  await expect(page).toHaveURL(hashPattern(firstScene.id, firstSceneStepCount));
  await page.keyboard.press("End");
  await expect(page).toHaveURL(hashPattern(lastScene.id, stepsOf(lastScene).length));
  await page.keyboard.press("Home");
  await expect(page).toHaveURL(hashPattern(firstScene.id, 1));
});

test("quick key presses are not lost", async ({ page }) => {
  await openDeck(page, `#${secondScene.id}/1`);

  for (let pressIndex = 0; pressIndex < firstSceneStepCount; pressIndex += 1) {
    await page.keyboard.press("ArrowLeft");
  }
  await expect(page).toHaveURL(hashPattern(firstScene.id, 1));
});

test("one wheel burst moves exactly one step", async ({ page }) => {
  await openDeck(page);
  await page.mouse.move(800, 450);

  for (let eventIndex = 0; eventIndex < 25; eventIndex += 1) {
    await page.mouse.wheel(0, 30 - eventIndex);
  }
  await expect(page).toHaveURL(hashPattern(firstScene.id, 2));

  // After the gesture has ended and the transition is over, the next swipe moves again.
  await page.waitForTimeout(900);
  await page.mouse.wheel(0, 40);
  await expect(page).toHaveURL(hashPattern(firstScene.id, 3));
});

test("a reload keeps the current step", async ({ page }) => {
  await openDeck(page, `#${secondScene.id}/1`);
  await expect(page.getByRole("region", { name: secondScene.title })).toBeVisible();

  await page.reload();
  await expect(page.getByRole("region", { name: secondScene.title })).toBeVisible();
  await expect(page).toHaveURL(hashPattern(secondScene.id, 1));
});

test("an unknown address opens the first scene", async ({ page }) => {
  await openDeck(page, "#missing-scene/7");
  await expect(page.getByRole("region", { name: firstScene.title })).toBeVisible();
});

test("the overview shows every scene and opens the chosen one", async ({ page }) => {
  await openDeck(page);

  await page.keyboard.press("o");
  const overview = page.getByRole("dialog", { name: "Все сцены" });
  await expect(overview).toBeVisible();
  await expect(overview.getByRole("listitem")).toHaveCount(deckScenes.length);

  // While the overview is open the arrows do not move the talk.
  await page.keyboard.press("ArrowRight");
  await expect(page).not.toHaveURL(hashPattern(firstScene.id, 2));

  await overview.getByRole("button", { name: lastScene.title }).click();
  await expect(overview).toBeHidden();
  await expect(page).toHaveURL(hashPattern(lastScene.id, 1));
});

test("space still moves the talk after a control button was clicked", async ({ page }) => {
  await openDeck(page);
  await page.mouse.move(800, 450);

  await page.getByRole("button", { name: "Заметки выступающего (N)" }).click();
  const notes = page.getByRole("complementary", { name: "Заметки выступающего" });
  await expect(notes).toBeVisible();

  await page.keyboard.press("Space");
  await expect(page).toHaveURL(hashPattern(firstScene.id, 2));
  await expect(notes).toBeVisible();
});

test("ctrl+wheel is browser zoom, not a step", async ({ page }) => {
  await openDeck(page);
  await page.mouse.move(800, 450);

  await page.keyboard.down("Control");
  await page.mouse.wheel(0, 100);
  await page.keyboard.up("Control");
  await page.waitForTimeout(300);
  await expect(page).not.toHaveURL(hashPattern(firstScene.id, 2));
});

test("a held arrow moves only one step", async ({ page }) => {
  await openDeck(page);

  await page.evaluate(() => {
    for (let repeatIndex = 0; repeatIndex < 5; repeatIndex += 1) {
      const isRepeat = repeatIndex > 0;
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", repeat: isRepeat }));
    }
  });
  await expect(page).toHaveURL(hashPattern(firstScene.id, 2));
});

test("the overview takes focus and keeps Tab inside", async ({ page }) => {
  await openDeck(page, `#${secondScene.id}/1`);

  await page.keyboard.press("o");
  const currentCard = page
    .getByRole("dialog", { name: "Все сцены" })
    .getByRole("button", { name: secondScene.title });
  await expect(currentCard).toBeFocused();

  // The bar behind the dialog is inert, so Tab stays inside it.
  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Все сцены (O)" })).not.toBeFocused();
});

test("the icon sprite has every icon the content can use", async ({ request }) => {
  const response = await request.get("/icons/sprite.svg");
  expect(response.ok()).toBe(true);
  const sprite = await response.text();

  const missingIcons = ICON_NAMES.filter((name) => !sprite.includes(`<symbol id="${name}"`));
  expect(missingIcons).toEqual([]);
});

test("speaker notes follow the current step", async ({ page }) => {
  await openDeck(page);

  await page.keyboard.press("n");
  const notes = page.getByRole("complementary", { name: "Заметки выступающего" });
  await expect(notes).toContainText(`шаг 1 из ${firstSceneStepCount}`);

  await page.keyboard.press("ArrowRight");
  await expect(notes).toContainText(`шаг 2 из ${firstSceneStepCount}`);
});
