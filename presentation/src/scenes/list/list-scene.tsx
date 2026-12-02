"use client";

import { useRef } from "react";
import type { ListSceneContent } from "@/content/types";
import { TextWithIcon } from "@/icons/text-with-icon";
import { HighlightedText } from "../highlighted-text";
import { DIMMED_OPACITY, REVEAL_FROM, REVEAL_TO, requireElements } from "../reveal";
import type { SceneProps } from "../scene-props";
import { stepLabel, useSceneTimeline } from "../use-scene-timeline";
import styles from "./list-scene.module.css";

export function ListScene({ content, step, mode }: SceneProps<ListSceneContent>) {
  const scopeRef = useRef<HTMLElement>(null);
  const headerRef = useRef<HTMLElement>(null);
  const itemRefs = useRef<(HTMLLIElement | null)[]>([]);
  const pointRefs = useRef<(HTMLSpanElement | null)[]>([]);

  useSceneTimeline({
    scope: scopeRef,
    step,
    mode,
    build: (timeline) => {
      const itemCount = content.items.length;
      const items = requireElements(itemRefs.current, itemCount, content.title);
      const points = requireElements(pointRefs.current, itemCount, content.title);

      timeline.fromTo(headerRef.current, REVEAL_FROM, REVEAL_TO);
      timeline.fromTo(items[0], REVEAL_FROM, REVEAL_TO, "<0.2");
      timeline.addLabel(stepLabel(0));

      // The violet point marks the item being discussed; the earlier ones fade back.
      items.slice(1).forEach((item, index) => {
        timeline.to(points[index], { opacity: DIMMED_OPACITY, duration: 0.5 });
        timeline.fromTo(item, REVEAL_FROM, REVEAL_TO, "<");
        timeline.addLabel(stepLabel(index + 1));
      });
    },
  });

  return (
    <section ref={scopeRef} className={styles.scene} aria-label={content.title}>
      <header ref={headerRef}>
        <p className={styles.kicker}>{content.kicker}</p>
        <h2 className={styles.heading}>
          <HighlightedText text={content.heading} highlights={content.headingHighlights ?? []} />
        </h2>
      </header>
      <ol className={styles.items}>
        {content.items.map((item, index) => (
          <li
            key={item.title}
            ref={(element) => {
              itemRefs.current[index] = element;
            }}
          >
            <span className={styles.rule} aria-hidden="true">
              <span
                ref={(element) => {
                  pointRefs.current[index] = element;
                }}
                className={styles.point}
              />
            </span>
            <h3 className={styles.itemTitle}>
              <TextWithIcon text={item.title} icon={item.icon} />
            </h3>
            <p className={styles.itemText}>{item.text}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
