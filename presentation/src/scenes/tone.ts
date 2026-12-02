import type { Tone } from "@/content/types";
import styles from "./tone.module.css";

export function toneClass(tone: Tone): string {
  return styles[tone];
}

/**
 * GSAP needs a real colour value to tween to; the CSS variable stays the source of truth.
 * The computed value already has `var(--accent)` substituted.
 */
export function readToneColor(tone: Tone): string {
  const color = getComputedStyle(document.documentElement)
    .getPropertyValue(`--tone-${tone}`)
    .trim();
  if (!color) throw new Error(`В globals.css не задан цвет --tone-${tone}`);
  return color;
}
