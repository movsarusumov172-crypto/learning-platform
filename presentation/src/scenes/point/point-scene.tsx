"use client";

import { gsap } from "gsap";
import { MotionPathPlugin } from "gsap/MotionPathPlugin";
import { useId, useRef } from "react";
import { LOGO } from "@/brand/logo-geometry";
import { logoGradientIds, LogoGradients } from "@/brand/logo-gradients";
import type { PointSceneContent } from "@/content/types";
import type { SceneProps } from "../scene-props";
import { stepLabel, useSceneTimeline } from "../use-scene-timeline";
import styles from "./point-scene.module.css";

gsap.registerPlugin(MotionPathPlugin);

/** Size of the mark while the point draws it, and after it steps back for the name. */
const DRAWING_SCALE = 0.78;
const TITLE_SCALE = 0.36;
/** Where the mark centre sits, relative to the stage centre, when the name is shown. */
const TITLE_MARK_OFFSET_Y = -140;
const GLOW_RADIUS_FACTOR = 3;

const STAGE_CENTER = { x: 960, y: 540 };

/** Hides a stroked path completely, ready to be drawn from its start. */
function hideStroke(path: SVGPathElement): void {
  const length = path.getTotalLength();
  gsap.set(path, { strokeDasharray: length, strokeDashoffset: length });
}

export function PointScene({ content, step, mode }: SceneProps<PointSceneContent>) {
  const scopeRef = useRef<HTMLElement>(null);
  const markRef = useRef<SVGGElement>(null);
  const penRef = useRef<SVGGElement>(null);
  const glowRef = useRef<SVGCircleElement>(null);
  const creaseRef = useRef<SVGPathElement>(null);
  const climbRef = useRef<SVGPathElement>(null);
  const descentRef = useRef<SVGPathElement>(null);
  const brandNameRef = useRef<HTMLHeadingElement>(null);
  const taglineRef = useRef<HTMLParagraphElement>(null);
  const svgIds = useId();
  const gradientIds = logoGradientIds(svgIds);
  const maskId = `${svgIds}-reveal`;

  useSceneTimeline({
    scope: scopeRef,
    step,
    mode,
    build: (timeline) => {
      const mark = markRef.current;
      const pen = penRef.current;
      const climb = climbRef.current;
      const descent = descentRef.current;
      if (!mark || !pen || !climb || !descent) {
        throw new Error("Сцена «Точка»: элементы логотипа не отрисованы");
      }

      gsap.set(mark, { scale: DRAWING_SCALE, svgOrigin: "0 0" });
      gsap.set(pen, { x: LOGO.center.x, y: LOGO.center.y });
      hideStroke(climb);
      hideStroke(descent);
      gsap.set(creaseRef.current, { opacity: 0 });

      // Step 1: a point appears in the dark.
      // The point is drawn around its own (0, 0), so it scales about its centre.
      timeline.fromTo(
        pen,
        { scale: 0, opacity: 0, svgOrigin: "0 0" },
        { scale: 1, opacity: 1, duration: 1.6, ease: "expo.out" },
      );
      timeline.addLabel(stepLabel(0));

      // Step 2: the point climbs the slope, laying the ribbon behind it, and rises as the sun.
      timeline.to(pen, {
        x: LOGO.climbStart.x,
        y: LOGO.climbStart.y,
        duration: 0.8,
        ease: "power3.inOut",
      });
      timeline.to(climb, { strokeDashoffset: 0, duration: 2.2, ease: "power1.inOut" });
      timeline.to(pen, { motionPath: { path: climb }, duration: 2.2, ease: "power1.inOut" }, "<");
      timeline.to(descent, { strokeDashoffset: 0, duration: 0.7, ease: "power2.out" });
      timeline.to(pen, { x: LOGO.sun.x, y: LOGO.sun.y, duration: 1.1, ease: "expo.out" }, "<");
      timeline.to(creaseRef.current, { opacity: 1, duration: 0.6 }, "<0.2");
      timeline.fromTo(
        glowRef.current,
        { scale: 0.6, svgOrigin: "0 0" },
        { scale: 1, duration: 1.2, ease: "expo.out" },
        "<",
      );
      timeline.addLabel(stepLabel(1));

      // Step 3: the mark steps back and the name appears.
      timeline.to(mark, {
        scale: TITLE_SCALE,
        y: TITLE_MARK_OFFSET_Y,
        duration: 1.4,
        ease: "expo.inOut",
      });
      timeline.fromTo(
        [brandNameRef.current, taglineRef.current],
        { opacity: 0, y: 48, filter: "blur(12px)" },
        { opacity: 1, y: 0, filter: "blur(0px)", duration: 1.2, ease: "expo.out", stagger: 0.18 },
        "-=0.7",
      );
      timeline.addLabel(stepLabel(2));
    },
  });

  return (
    <section ref={scopeRef} className={styles.scene} aria-label={content.title}>
      <svg className={styles.canvas} viewBox="0 0 1920 1080" aria-hidden="true">
        <defs>
          <LogoGradients ids={gradientIds} />
          {/* The ribbon is shown only where the point has already passed. */}
          <mask id={maskId} maskUnits="userSpaceOnUse" x="0" y="0" width="1254" height="1254">
            <path
              ref={climbRef}
              className={styles.revealStroke}
              d={LOGO.climbPath}
              strokeWidth={LOGO.revealStrokeWidth}
            />
            <path
              ref={descentRef}
              className={`${styles.revealStroke} ${styles.revealStrokeRound}`}
              d={LOGO.descentPath}
              strokeWidth={LOGO.revealStrokeWidth}
            />
          </mask>
        </defs>

        <g transform={`translate(${STAGE_CENTER.x} ${STAGE_CENTER.y})`}>
          <g ref={markRef}>
            <g transform={`translate(${-LOGO.center.x} ${-LOGO.center.y})`}>
              <g mask={`url(#${maskId})`}>
                <path d={LOGO.ribbonPath} fill={`url(#${gradientIds.ribbon})`} />
                <path ref={creaseRef} d={LOGO.creasePath} fill="var(--brand-crease)" />
              </g>
              <g ref={penRef}>
                <circle
                  ref={glowRef}
                  className={mode === "live" ? styles.glowBreathing : undefined}
                  r={LOGO.sun.radius * GLOW_RADIUS_FACTOR}
                  fill={`url(#${gradientIds.glow})`}
                />
                <circle r={LOGO.sun.radius} fill={`url(#${gradientIds.sun})`} />
              </g>
            </g>
          </g>
        </g>
      </svg>

      <div className={styles.wordmark}>
        <h1 ref={brandNameRef} className={styles.brandName}>
          {content.brandName}
        </h1>
        <p ref={taglineRef} className={styles.tagline}>
          {content.tagline}
        </p>
      </div>
    </section>
  );
}
