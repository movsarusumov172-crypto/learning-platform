"use client";

import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import styles from "./stage.module.css";

/** Scenes are composed on a fixed 16:9 canvas and scaled to fit any screen. */
const STAGE_WIDTH = 1920;
const STAGE_HEIGHT = 1080;

export function Stage({ children }: { children: ReactNode }) {
  const frameRef = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(0);

  useLayoutEffect(() => {
    const frame = frameRef.current;
    if (!frame) return;

    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setScale(Math.min(width / STAGE_WIDTH, height / STAGE_HEIGHT));
    });
    observer.observe(frame);
    return () => observer.disconnect();
  }, []);

  const isMeasured = scale > 0;
  return (
    <div ref={frameRef} className={styles.frame}>
      <div
        className={styles.stage}
        style={{
          transform: `translate(-50%, -50%) scale(${scale})`,
          visibility: isMeasured ? "visible" : "hidden",
        }}
      >
        {children}
      </div>
    </div>
  );
}
