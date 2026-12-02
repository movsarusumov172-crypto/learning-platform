/**
 * `live` — the scene is on stage and animates between steps.
 * `static` — the final state without motion: overview thumbnails and the printed backup.
 */
export type SceneMode = "live" | "static";

export interface SceneProps<Content> {
  content: Content;
  step: number;
  mode: SceneMode;
}
