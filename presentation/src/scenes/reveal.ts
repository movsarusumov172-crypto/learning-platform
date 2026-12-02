/** The one entrance used by every text block, so all scenes move with the same voice. */
export const REVEAL_FROM = { opacity: 0, y: 36, filter: "blur(10px)" };
export const REVEAL_TO = { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.9, ease: "expo.out" };

/** Earlier items step back when a new one appears, so the eye goes to the new one. */
export const DIMMED_OPACITY = 0.32;

/** Refs collected from a list must all exist before the timeline is built. */
export function requireElements<RenderedElement>(
  elements: (RenderedElement | null)[],
  expectedCount: number,
  sceneTitle: string,
): RenderedElement[] {
  const present = elements.slice(0, expectedCount).filter((element) => element !== null);
  if (present.length !== expectedCount) {
    throw new Error(
      `Сцена «${sceneTitle}»: отрисовано ${present.length} из ${expectedCount} пунктов`,
    );
  }
  return present;
}
