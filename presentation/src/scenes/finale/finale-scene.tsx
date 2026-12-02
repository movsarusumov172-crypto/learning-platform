"use client";

import { useRef } from "react";
import { LogoMark } from "@/brand/logo-mark";
import type { FinaleSceneContent } from "@/content/types";
import { REVEAL_FROM, REVEAL_TO } from "../reveal";
import type { SceneProps } from "../scene-props";
import { stepLabel, useSceneTimeline } from "../use-scene-timeline";
import styles from "./finale-scene.module.css";

export function FinaleScene({ content, step, mode }: SceneProps<FinaleSceneContent>) {
  const scopeRef = useRef<HTMLElement>(null);
  const backdropRef = useRef<HTMLImageElement>(null);
  const markRef = useRef<HTMLDivElement>(null);
  const textRef = useRef<HTMLDivElement>(null);

  useSceneTimeline({
    scope: scopeRef,
    step,
    mode,
    build: (timeline) => {
      if (backdropRef.current) {
        // The peak slowly comes out of the dark, like the point at the start of the talk.
        timeline.fromTo(
          backdropRef.current,
          { opacity: 0, scale: 1.06 },
          { opacity: 1, scale: 1, duration: 2.4, ease: "power2.out" },
        );
      }
      timeline.fromTo(
        markRef.current,
        { opacity: 0, scale: 0.86 },
        { opacity: 1, scale: 1, duration: 1.4, ease: "expo.out" },
        "<0.4",
      );
      timeline.fromTo(textRef.current, REVEAL_FROM, REVEAL_TO, "<0.35");
      timeline.addLabel(stepLabel(0));
    },
  });

  const sceneClass = content.backdrop ? `${styles.scene} ${styles.hasBackdrop}` : styles.scene;
  return (
    <section ref={scopeRef} className={sceneClass} aria-label={content.title}>
      {content.backdrop && (
        // Decorative photo; the static export has no image optimizer.
        // eslint-disable-next-line @next/next/no-img-element
        <img ref={backdropRef} className={styles.backdrop} src={content.backdrop} alt="" />
      )}
      <div ref={markRef}>
        <LogoMark className={styles.mark} />
      </div>
      <div ref={textRef}>
        <h2 className={styles.brandName}>{content.brandName}</h2>
        <p className={styles.message}>{content.message}</p>
      </div>
    </section>
  );
}
