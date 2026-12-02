"use client";

import { useId, useRef } from "react";
import type { FlowNode, FlowSceneContent } from "@/content/types";
import { TextWithIcon } from "@/icons/text-with-icon";
import { HighlightedText } from "../highlighted-text";
import { REVEAL_FROM, REVEAL_TO, requireElements } from "../reveal";
import type { SceneProps } from "../scene-props";
import { readToneColor, toneClass } from "../tone";
import { stepLabel, useSceneTimeline } from "../use-scene-timeline";
import styles from "./flow-scene.module.css";

/**
 * Geometry on the 1920 × 1080 stage. LINE_Y must match `.label` bottom and `.caption` top
 * in flow-scene.module.css.
 */
const LINE_Y = 620;
const LINE_START_X = 240;
const LINE_END_X = 1680;
const NODE_GAP_PX = 40;
const POINT_RADIUS = 18;
const VISITED_RADIUS = 8;
/** Passed nodes stay readable: the chain is read as a whole at the end of the scene. */
const PASSED_NODE_OPACITY = 0.55;

function nodePositions(nodeCount: number): number[] {
  const spacing = (LINE_END_X - LINE_START_X) / (nodeCount - 1);
  return Array.from({ length: nodeCount }, (_, index) => LINE_START_X + index * spacing);
}

/** A node without a tone is plain white; the travelling point is then our violet. */
function paintClass(node: FlowNode): string {
  return node.tone ? toneClass(node.tone) : styles.neutral;
}

function penColor(node: FlowNode): string {
  return readToneColor(node.tone ?? "growth");
}

export function FlowScene({ content, step, mode }: SceneProps<FlowSceneContent>) {
  const scopeRef = useRef<HTMLElement>(null);
  const headerRef = useRef<HTMLElement>(null);
  const baseLineRef = useRef<SVGLineElement>(null);
  const penRef = useRef<SVGGElement>(null);
  const footnoteRef = useRef<HTMLParagraphElement>(null);
  const segmentRefs = useRef<(SVGLineElement | null)[]>([]);
  const visitedRefs = useRef<(SVGCircleElement | null)[]>([]);
  const nodeRefs = useRef<(HTMLLIElement | null)[]>([]);
  const glowId = `${useId()}-glow`;

  const positions = nodePositions(content.nodes.length);
  const nodeWidth = positions[1] - positions[0] - NODE_GAP_PX;

  useSceneTimeline({
    scope: scopeRef,
    step,
    mode,
    build: (timeline) => {
      const nodeCount = content.nodes.length;
      const nodes = requireElements(nodeRefs.current, nodeCount, content.title);
      const visitedPoints = requireElements(visitedRefs.current, nodeCount, content.title);
      const segments = requireElements(segmentRefs.current, nodeCount - 1, content.title);
      const pen = penRef.current;

      timeline.fromTo(headerRef.current, REVEAL_FROM, REVEAL_TO);
      timeline.fromTo(
        baseLineRef.current,
        { attr: { x2: LINE_START_X } },
        { attr: { x2: LINE_END_X }, duration: 1.4, ease: "expo.inOut" },
        "<",
      );
      timeline.fromTo(
        pen,
        {
          scale: 0,
          opacity: 0,
          color: penColor(content.nodes[0]),
          svgOrigin: `${LINE_START_X} ${LINE_Y}`,
        },
        { scale: 1, opacity: 1, duration: 0.9, ease: "expo.out" },
        "<0.3",
      );
      timeline.fromTo(nodes[0], REVEAL_FROM, REVEAL_TO, "<0.1");
      timeline.addLabel(stepLabel(0));

      // Each step: the point leaves a mark in its colour, travels on and takes the next colour.
      nodes.slice(1).forEach((node, index) => {
        const nextNode = content.nodes[index + 1];
        const targetX = positions[index + 1];
        timeline.set(visitedPoints[index], { opacity: 1 });
        timeline.to(pen, {
          x: targetX - LINE_START_X,
          color: penColor(nextNode),
          duration: 1,
          ease: "expo.inOut",
        });
        timeline.fromTo(
          segments[index],
          { attr: { x2: positions[index] } },
          { attr: { x2: targetX }, duration: 1, ease: "expo.inOut" },
          "<",
        );
        timeline.to(nodes[index], { opacity: PASSED_NODE_OPACITY, duration: 0.6 }, "<");
        timeline.fromTo(node, REVEAL_FROM, REVEAL_TO, "<0.45");
        const isLastNode = index + 1 === nodeCount - 1;
        if (isLastNode && footnoteRef.current) {
          timeline.fromTo(footnoteRef.current, REVEAL_FROM, REVEAL_TO, "<0.3");
        }
        timeline.addLabel(stepLabel(index + 1));
      });
    },
  });

  return (
    <section ref={scopeRef} className={styles.scene} aria-label={content.title}>
      <header ref={headerRef} className={styles.header}>
        <p className={styles.kicker}>{content.kicker}</p>
        <h2 className={styles.heading}>
          <HighlightedText text={content.heading} highlights={content.headingHighlights ?? []} />
        </h2>
      </header>

      <svg className={styles.canvas} viewBox="0 0 1920 1080" aria-hidden="true">
        <line
          ref={baseLineRef}
          className={styles.baseLine}
          x1={LINE_START_X}
          y1={LINE_Y}
          x2={LINE_END_X}
          y2={LINE_Y}
        />
        {/* Segment i leads to node i + 1 and takes its colour. */}
        {positions.slice(1).map((x, index) => (
          <line
            key={x}
            ref={(element) => {
              segmentRefs.current[index] = element;
            }}
            className={`${styles.segment} ${paintClass(content.nodes[index + 1])}`}
            x1={positions[index]}
            y1={LINE_Y}
            x2={positions[index]}
            y2={LINE_Y}
          />
        ))}
        {positions.map((x, index) => (
          <circle
            key={x}
            ref={(element) => {
              visitedRefs.current[index] = element;
            }}
            className={`${styles.visitedPoint} ${paintClass(content.nodes[index])}`}
            cx={x}
            cy={LINE_Y}
            r={VISITED_RADIUS}
          />
        ))}
        {/* The glow lives inside the point so `currentColor` follows the point's colour. */}
        <g ref={penRef}>
          <defs>
            <radialGradient id={glowId}>
              <stop offset="0" stopColor="currentColor" stopOpacity="0.5" />
              <stop offset="1" stopColor="currentColor" stopOpacity="0" />
            </radialGradient>
          </defs>
          <circle cx={LINE_START_X} cy={LINE_Y} r={POINT_RADIUS * 6} fill={`url(#${glowId})`} />
          <circle cx={LINE_START_X} cy={LINE_Y} r={POINT_RADIUS} fill="currentColor" />
        </g>
      </svg>

      <ol className={styles.nodes}>
        {content.nodes.map((node, index) => (
          <li
            key={node.label}
            ref={(element) => {
              nodeRefs.current[index] = element;
            }}
            className={styles.node}
            style={{ left: `${positions[index]}px`, width: `${nodeWidth}px` }}
          >
            <h3 className={`${styles.label} ${paintClass(node)}`}>
              <TextWithIcon text={node.label} icon={node.icon} />
            </h3>
            <p className={styles.caption}>{node.caption}</p>
          </li>
        ))}
      </ol>

      {content.footnote && (
        <p ref={footnoteRef} className={styles.footnote}>
          {content.footnote}
        </p>
      )}
    </section>
  );
}
