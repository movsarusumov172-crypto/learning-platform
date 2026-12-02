import { stepsOf } from "@/content/scene-steps";
import type { SceneContent } from "@/content/types";
import styles from "./speaker-notes.module.css";

interface SpeakerNotesProps {
  scene: SceneContent;
  step: number;
  nextStepNotes: string | null;
}

/** Notes for the current step and a hint of the next one, for rehearsals and the laptop screen. */
export function SpeakerNotes({ scene, step, nextStepNotes }: SpeakerNotesProps) {
  const sceneSteps = stepsOf(scene);
  return (
    <aside className={styles.panel} aria-label="Заметки выступающего" aria-live="polite">
      <p className={styles.meta}>
        {scene.title} · шаг {step + 1} из {sceneSteps.length}
      </p>
      <p className={styles.notes}>{sceneSteps[step].notes}</p>
      {nextStepNotes && <p className={styles.next}>Дальше: {nextStepNotes}</p>}
    </aside>
  );
}
