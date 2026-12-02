import type { MouseEvent } from "react";
import { Icon } from "@/icons/icon";
import styles from "./deck-controls.module.css";

interface DeckControlsProps {
  isVisible: boolean;
  /** Behind the overview the bar must not take keyboard focus. */
  isInert: boolean;
  sceneNumber: number;
  sceneCount: number;
  sceneTitle: string;
  stepNumber: number;
  stepCount: number;
  isFullscreen: boolean;
  onToggleOverview: () => void;
  onToggleNotes: () => void;
  onToggleFullscreen: () => void;
}

/**
 * A mouse click must not leave focus on the button: otherwise the next Space from the
 * speaker presses the button again instead of moving the talk. Tab focus still works.
 */
function keepFocusOnPage(event: MouseEvent<HTMLButtonElement>) {
  event.preventDefault();
}

/** Appears on mouse movement and hides itself, so the audience sees only the scene. */
export function DeckControls(props: DeckControlsProps) {
  const counter = String(props.sceneNumber).padStart(2, "0");
  const total = String(props.sceneCount).padStart(2, "0");

  return (
    <nav
      className={props.isVisible ? `${styles.bar} ${styles.isVisible}` : styles.bar}
      aria-label="Управление презентацией"
      inert={props.isInert}
    >
      <p className={styles.position}>
        <span className={styles.counter}>
          {counter} / {total}
        </span>
        {props.sceneTitle}
        {props.stepCount > 1 && (
          <span className={styles.step}>
            шаг {props.stepNumber} из {props.stepCount}
          </span>
        )}
      </p>
      <button
        type="button"
        className={styles.button}
        onMouseDown={keepFocusOnPage}
        onClick={props.onToggleOverview}
        aria-label="Все сцены (O)"
      >
        <Icon name="layout-grid" />
      </button>
      <button
        type="button"
        className={styles.button}
        onMouseDown={keepFocusOnPage}
        onClick={props.onToggleNotes}
        aria-label="Заметки выступающего (N)"
      >
        <Icon name="notebook-pen" />
      </button>
      <button
        type="button"
        className={styles.button}
        onMouseDown={keepFocusOnPage}
        onClick={props.onToggleFullscreen}
        aria-label={props.isFullscreen ? "Выйти из полноэкранного режима (F)" : "Во весь экран (F)"}
      >
        <Icon name={props.isFullscreen ? "minimize" : "maximize"} />
      </button>
    </nav>
  );
}
