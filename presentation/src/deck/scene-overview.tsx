import { useEffect, useRef } from "react";
import { stepsOf } from "@/content/scene-steps";
import type { SceneContent } from "@/content/types";
import { renderScene } from "@/scenes/registry";
import { Icon } from "@/icons/icon";
import { Stage } from "./stage";
import styles from "./scene-overview.module.css";

interface SceneOverviewProps {
  scenes: SceneContent[];
  currentSceneIndex: number;
  onSelect: (sceneIndex: number) => void;
  onClose: () => void;
}

/** Every scene in its final state; choosing one starts it from the first step. */
export function SceneOverview({
  scenes,
  currentSceneIndex,
  onSelect,
  onClose,
}: SceneOverviewProps) {
  const currentCardRef = useRef<HTMLButtonElement>(null);

  // A modal dialog takes focus on open and gives it back on close.
  useEffect(() => {
    const previouslyFocused =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    currentCardRef.current?.focus();
    return () => previouslyFocused?.focus();
  }, []);

  return (
    <div className={styles.overlay} role="dialog" aria-modal="true" aria-label="Все сцены">
      <header className={styles.header}>
        <h2 className={styles.title}>Все сцены</h2>
        <button type="button" className={styles.close} onClick={onClose} aria-label="Закрыть (O)">
          <Icon name="x" />
        </button>
      </header>
      <ol className={styles.grid} data-scrollable>
        {scenes.map((scene, sceneIndex) => (
          <li key={scene.id}>
            <button
              ref={sceneIndex === currentSceneIndex ? currentCardRef : undefined}
              type="button"
              className={
                sceneIndex === currentSceneIndex
                  ? `${styles.card} ${styles.isCurrent}`
                  : styles.card
              }
              onClick={() => onSelect(sceneIndex)}
              aria-current={sceneIndex === currentSceneIndex ? "step" : undefined}
            >
              <span className={styles.preview} aria-hidden="true">
                <Stage>
                  {renderScene({
                    content: scene,
                    step: stepsOf(scene).length - 1,
                    mode: "static",
                  })}
                </Stage>
              </span>
              <span className={styles.caption}>
                <span className={styles.number}>{String(sceneIndex + 1).padStart(2, "0")}</span>
                {scene.title}
              </span>
            </button>
          </li>
        ))}
      </ol>
    </div>
  );
}
