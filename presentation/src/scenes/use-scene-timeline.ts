import { gsap } from "gsap";
import { useLayoutEffect, useRef, type RefObject } from "react";
import type { SceneMode } from "./scene-props";

const REWIND_DURATION_S = 0.6;

/** Label placed at the moment step `index` is fully revealed. */
export function stepLabel(index: number): string {
  return `step-${index}`;
}

interface SceneTimelineOptions {
  scope: RefObject<HTMLElement | null>;
  step: number;
  mode: SceneMode;
  /** Adds the tweens of every step and a `stepLabel(i)` after each one. Called once. */
  build: (timeline: gsap.core.Timeline) => void;
}

function prefersReducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/**
 * Drives one paused GSAP timeline per scene. Moving forward plays to the next label,
 * moving back reverses to the previous one, so the speaker controls every animation.
 */
export function useSceneTimeline({ scope, step, mode, build }: SceneTimelineOptions): void {
  const timelineRef = useRef<gsap.core.Timeline | null>(null);
  const playheadRef = useRef<gsap.core.Tween | null>(null);
  const hasPlayedRef = useRef(false);
  const buildRef = useRef(build);

  useLayoutEffect(() => {
    const context = gsap.context(() => {
      const timeline = gsap.timeline({ paused: true });
      buildRef.current(timeline);
      timelineRef.current = timeline;
    }, scope);

    return () => {
      playheadRef.current?.kill();
      context.revert();
      timelineRef.current = null;
      hasPlayedRef.current = false;
    };
  }, [scope]);

  useLayoutEffect(() => {
    const timeline = timelineRef.current;
    if (!timeline) return;

    playheadRef.current?.kill();
    const label = stepLabel(step);
    // Arriving mid-scene (going back, reload, overview) shows the step at once, without replay.
    const shouldJump =
      mode === "static" || prefersReducedMotion() || (!hasPlayedRef.current && step > 0);
    hasPlayedRef.current = true;

    if (shouldJump) {
      timeline.seek(label);
      return;
    }
    // Forward plays the choreography at its own pace; going back is a quick rewind.
    const isBackward = timeline.labels[label] < timeline.time();
    playheadRef.current = timeline.tweenTo(
      label,
      isBackward ? { duration: REWIND_DURATION_S, ease: "power2.inOut" } : {},
    );
  }, [step, mode]);
}
