"use client";

import { useRef } from "react";
import type { StatementSceneContent } from "@/content/types";
import { DIMMED_OPACITY, REVEAL_FROM, REVEAL_TO, requireElements } from "../reveal";
import type { SceneProps } from "../scene-props";
import { stepLabel, useSceneTimeline } from "../use-scene-timeline";
import styles from "./statement-scene.module.css";

export function StatementScene({ content, step, mode }: SceneProps<StatementSceneContent>) {
  const scopeRef = useRef<HTMLElement>(null);
  const kickerRef = useRef<HTMLParagraphElement>(null);
  const imageRef = useRef<HTMLImageElement>(null);
  const lineRefs = useRef<(HTMLParagraphElement | null)[]>([]);

  useSceneTimeline({
    scope: scopeRef,
    step,
    mode,
    build: (timeline) => {
      const lines = requireElements(lineRefs.current, content.lines.length, content.title);

      timeline.fromTo(kickerRef.current, REVEAL_FROM, REVEAL_TO);
      if (imageRef.current) {
        timeline.fromTo(
          imageRef.current,
          { opacity: 0, x: 80 },
          { opacity: 1, x: 0, duration: 1.4, ease: "expo.out" },
          "<",
        );
      }
      timeline.fromTo(lines[0], REVEAL_FROM, REVEAL_TO, "<0.15");
      timeline.addLabel(stepLabel(0));

      lines.slice(1).forEach((line, index) => {
        timeline.to(lines[index], { opacity: DIMMED_OPACITY, duration: 0.6, ease: "power2.out" });
        timeline.fromTo(line, REVEAL_FROM, REVEAL_TO, "<");
        timeline.addLabel(stepLabel(index + 1));
      });
    },
  });

  const sceneClass = content.image ? `${styles.scene} ${styles.hasImage}` : styles.scene;
  return (
    <section ref={scopeRef} className={sceneClass} aria-label={content.title}>
      <p ref={kickerRef} className={styles.kicker}>
        {content.kicker}
      </p>
      <div className={styles.lines}>
        {content.lines.map((line, index) => (
          <p
            key={line.text}
            ref={(element) => {
              lineRefs.current[index] = element;
            }}
            className={styles.line}
          >
            {line.text}
          </p>
        ))}
      </div>
      {content.image && (
        // A plain img: the static export has no image optimizer, and the file is already small.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          ref={imageRef}
          className={styles.image}
          src={content.image.src}
          alt={content.image.alt}
        />
      )}
    </section>
  );
}
