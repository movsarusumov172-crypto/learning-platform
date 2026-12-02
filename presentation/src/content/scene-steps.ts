import type { SceneContent, SceneKind, SceneStep } from "./types";

/** `point-scene.tsx` animates exactly this many steps; its text cannot change that. */
export const POINT_STEP_COUNT = 3;

/** Item-driven scenes: one item is one step. Limits keep the layout readable on a projector. */
const ITEM_LIMITS: Record<"statement" | "list" | "flow", { min: number; max: number }> = {
  statement: { min: 1, max: 4 },
  list: { min: 2, max: 5 },
  flow: { min: 2, max: 6 },
};

const FIXED_STEP_COUNTS: Partial<Record<SceneKind, number>> = {
  point: POINT_STEP_COUNT,
  finale: 1,
  draft: 1,
};

const SCENE_ID_PATTERN = /^[a-z][a-z0-9-]*$/;

/** Every reveal step of a scene with its speaker notes, in order. */
export function stepsOf(scene: SceneContent): SceneStep[] {
  switch (scene.kind) {
    case "statement":
      return scene.lines;
    case "list":
      return scene.items;
    case "flow":
      return scene.nodes;
    case "point":
    case "finale":
    case "draft":
      return scene.steps;
  }
}

/** A highlight must quote its heading exactly, or the colour silently would not appear. */
function checkHighlights(scene: SceneContent): void {
  if (scene.kind !== "list" && scene.kind !== "flow") return;
  for (const highlight of scene.headingHighlights ?? []) {
    if (!scene.heading.includes(highlight.text)) {
      throw new Error(
        `Сцена «${scene.title}»: в заголовке «${scene.heading}» нет текста «${highlight.text}»`,
      );
    }
  }
}

function checkStepCount(scene: SceneContent): void {
  const stepCount = stepsOf(scene).length;
  const fixedCount = FIXED_STEP_COUNTS[scene.kind];
  if (fixedCount !== undefined && stepCount !== fixedCount) {
    throw new Error(
      `Сцена «${scene.title}» (${scene.kind}) ожидает шагов: ${fixedCount}, ` +
        `в presentation.ts указано: ${stepCount}`,
    );
  }

  if (scene.kind === "statement" || scene.kind === "list" || scene.kind === "flow") {
    const { min, max } = ITEM_LIMITS[scene.kind];
    if (stepCount < min || stepCount > max) {
      throw new Error(
        `Сцена «${scene.title}» (${scene.kind}): пунктов должно быть от ${min} до ${max}, ` +
          `указано: ${stepCount}`,
      );
    }
  }
}

/**
 * Keeps enabled scenes and checks the content file. A mistake there stops the build
 * with a message that names the scene, instead of breaking the talk on stage.
 */
export function prepareScenes(allScenes: SceneContent[]): SceneContent[] {
  const enabledScenes = allScenes.filter((scene) => scene.enabled);
  if (enabledScenes.length === 0) {
    throw new Error("В presentation.ts нет ни одной сцены с enabled: true");
  }

  const seenIds = new Set<string>();
  for (const scene of enabledScenes) {
    if (!SCENE_ID_PATTERN.test(scene.id)) {
      throw new Error(`Сцена «${scene.title}»: id «${scene.id}» — только латиница, цифры и дефис`);
    }
    if (seenIds.has(scene.id)) {
      throw new Error(`Сцена «${scene.title}»: id «${scene.id}» уже занят другой сценой`);
    }
    seenIds.add(scene.id);
    checkStepCount(scene);
    checkHighlights(scene);
  }
  return enabledScenes;
}
