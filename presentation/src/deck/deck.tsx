"use client";

import { AnimatePresence, MotionConfig, motion } from "motion/react";
import { useState } from "react";
import { scenes } from "@/content/presentation";
import { prepareScenes, stepsOf } from "@/content/scene-steps";
import { renderScene } from "@/scenes/registry";
import {
  replaceLocationHash,
  toggleFullscreen,
  useIsFullscreen,
  useIsPointerIdle,
  useLocationHash,
} from "./browser-state";
import { DeckControls } from "./deck-controls";
import {
  formatHash,
  lastPosition,
  nextPosition,
  parseHash,
  previousPosition,
  START_POSITION,
  type DeckPosition,
} from "./navigation";
import { SceneOverview } from "./scene-overview";
import { SpeakerNotes } from "./speaker-notes";
import { Stage } from "./stage";
import { useDeckInput } from "./use-deck-input";
import styles from "./deck.module.css";

const deckScenes = prepareScenes(scenes);
const sceneIds = deckScenes.map((scene) => scene.id);
const stepCounts = deckScenes.map((scene) => stepsOf(scene).length);

const CONTROLS_HIDE_DELAY_MS = 2500;
const SCENE_EASE = [0.22, 1, 0.36, 1] as const;

function goTo(position: DeckPosition) {
  replaceLocationHash(formatHash(position, sceneIds));
}

/**
 * Read from the address, not from React state: the hash changes at once, while the re-render
 * waits for `hashchange`. Two quick clicker presses must move two steps.
 */
function currentPosition(): DeckPosition {
  return parseHash(window.location.hash, sceneIds, stepCounts);
}

export function Deck() {
  const hash = useLocationHash();
  const isFullscreen = useIsFullscreen();
  const isPointerIdle = useIsPointerIdle(CONTROLS_HIDE_DELAY_MS);
  const [isOverviewOpen, setIsOverviewOpen] = useState(false);
  const [areNotesOpen, setAreNotesOpen] = useState(false);

  const position = parseHash(hash ?? "", sceneIds, stepCounts);
  const scene = deckScenes[position.sceneIndex];

  useDeckInput(
    {
      next: () => goTo(nextPosition(currentPosition(), stepCounts)),
      previous: () => goTo(previousPosition(currentPosition(), stepCounts)),
      first: () => goTo(START_POSITION),
      last: () => goTo(lastPosition(stepCounts)),
      toggleOverview: () => setIsOverviewOpen((isOpen) => !isOpen),
      toggleNotes: () => setAreNotesOpen((areOpen) => !areOpen),
      toggleFullscreen,
      closePanels: () => {
        setIsOverviewOpen(false);
        setAreNotesOpen(false);
      },
    },
    !isOverviewOpen,
  );

  // The scene depends on the hash, which exists only in the browser: render after hydration.
  if (hash === null) return <main className={styles.deck} />;

  const sceneSteps = stepsOf(scene);
  const isLastStep = position.step >= sceneSteps.length - 1;
  const nextScene = deckScenes[position.sceneIndex + 1];
  const nextSceneNotes = nextScene ? stepsOf(nextScene)[0].notes : null;
  const nextStepNotes = isLastStep ? nextSceneNotes : sceneSteps[position.step + 1].notes;

  return (
    <MotionConfig reducedMotion="user">
      <main className={isPointerIdle ? `${styles.deck} ${styles.isIdle}` : styles.deck}>
        <Stage>
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={scene.id}
              className={styles.sceneLayer}
              initial={{ opacity: 0, scale: 1.03, filter: "blur(14px)" }}
              animate={{ opacity: 1, scale: 1, filter: "blur(0px)" }}
              exit={{ opacity: 0, scale: 0.98, filter: "blur(10px)" }}
              transition={{ duration: 0.55, ease: SCENE_EASE }}
            >
              {renderScene({ content: scene, step: position.step, mode: "live" })}
            </motion.div>
          </AnimatePresence>
        </Stage>

        <DeckControls
          isVisible={!isPointerIdle}
          isInert={isOverviewOpen}
          sceneNumber={position.sceneIndex + 1}
          sceneCount={deckScenes.length}
          sceneTitle={scene.title}
          stepNumber={position.step + 1}
          stepCount={sceneSteps.length}
          isFullscreen={isFullscreen}
          onToggleOverview={() => setIsOverviewOpen((isOpen) => !isOpen)}
          onToggleNotes={() => setAreNotesOpen((areOpen) => !areOpen)}
          onToggleFullscreen={toggleFullscreen}
        />

        {areNotesOpen && (
          <SpeakerNotes scene={scene} step={position.step} nextStepNotes={nextStepNotes} />
        )}

        {isOverviewOpen && (
          <SceneOverview
            scenes={deckScenes}
            currentSceneIndex={position.sceneIndex}
            onSelect={(sceneIndex) => {
              goTo({ sceneIndex, step: 0 });
              setIsOverviewOpen(false);
            }}
            onClose={() => setIsOverviewOpen(false)}
          />
        )}
      </main>
    </MotionConfig>
  );
}
