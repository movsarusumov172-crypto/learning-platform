import type { DraftSceneContent } from "@/content/types";
import type { SceneProps } from "../scene-props";
import styles from "./draft-scene.module.css";

/** Placeholder that is openly marked as unfinished, so the talk can be rehearsed end to end. */
export function DraftScene({ content }: SceneProps<DraftSceneContent>) {
  return (
    <section className={styles.scene} aria-label={content.title}>
      <p className={styles.label}>Сцена в работе</p>
      <h2 className={styles.title}>{content.title}</h2>
      <p className={styles.summary}>{content.summary}</p>
    </section>
  );
}
