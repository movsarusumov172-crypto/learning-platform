/** Where the talk is: which scene and which reveal step inside it (both zero-based). */
export interface DeckPosition {
  sceneIndex: number;
  step: number;
}

export const START_POSITION: DeckPosition = { sceneIndex: 0, step: 0 };

/** `stepCounts[i]` is the number of reveal steps of scene `i`. */
export function nextPosition(position: DeckPosition, stepCounts: number[]): DeckPosition {
  const isLastStep = position.step >= stepCounts[position.sceneIndex] - 1;
  const isLastScene = position.sceneIndex >= stepCounts.length - 1;

  if (!isLastStep) return { ...position, step: position.step + 1 };
  if (isLastScene) return position;
  return { sceneIndex: position.sceneIndex + 1, step: 0 };
}

/** Going back into the previous scene lands on its last step, as in a slide deck. */
export function previousPosition(position: DeckPosition, stepCounts: number[]): DeckPosition {
  if (position.step > 0) return { ...position, step: position.step - 1 };
  if (position.sceneIndex === 0) return position;

  const previousSceneIndex = position.sceneIndex - 1;
  return { sceneIndex: previousSceneIndex, step: stepCounts[previousSceneIndex] - 1 };
}

export function lastPosition(stepCounts: number[]): DeckPosition {
  const sceneIndex = stepCounts.length - 1;
  return { sceneIndex, step: stepCounts[sceneIndex] - 1 };
}

/** The hash shows the step one-based for people: `#point/2` is the second step. */
export function formatHash(position: DeckPosition, sceneIds: string[]): string {
  return `#${sceneIds[position.sceneIndex]}/${position.step + 1}`;
}

/** Unknown scenes and out-of-range steps fall back to the nearest valid position. */
export function parseHash(hash: string, sceneIds: string[], stepCounts: number[]): DeckPosition {
  const [sceneId, rawStep] = hash.replace(/^#/, "").split("/");
  const sceneIndex = sceneIds.indexOf(sceneId);
  if (sceneIndex === -1) return START_POSITION;

  const parsedStep = Number.parseInt(rawStep ?? "1", 10);
  const oneBasedStep = Number.isInteger(parsedStep) ? parsedStep : 1;
  const maxStep = stepCounts[sceneIndex] - 1;
  const step = Math.min(Math.max(oneBasedStep - 1, 0), maxStep);
  return { sceneIndex, step };
}
