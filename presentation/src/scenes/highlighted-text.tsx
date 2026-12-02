import type { Highlight } from "@/content/types";
import { toneClass } from "./tone";

interface Segment {
  text: string;
  highlight: Highlight | null;
}

/** Splits the text into plain and painted parts, in reading order. */
function splitIntoSegments(text: string, highlights: Highlight[]): Segment[] {
  const found = highlights
    .map((highlight) => ({ highlight, start: text.indexOf(highlight.text) }))
    .filter(({ start }) => start !== -1)
    .sort((first, second) => first.start - second.start);

  const segments: Segment[] = [];
  let cursor = 0;
  for (const { highlight, start } of found) {
    if (start < cursor) continue;
    if (start > cursor) segments.push({ text: text.slice(cursor, start), highlight: null });
    segments.push({ text: highlight.text, highlight });
    cursor = start + highlight.text.length;
  }
  if (cursor < text.length) segments.push({ text: text.slice(cursor), highlight: null });
  return segments;
}

/** Missing highlights are reported by `prepareScenes` at build time, not here. */
export function HighlightedText({ text, highlights }: { text: string; highlights: Highlight[] }) {
  return splitIntoSegments(text, highlights).map((segment, index) =>
    segment.highlight ? (
      <span key={index} className={toneClass(segment.highlight.tone)}>
        {segment.text}
      </span>
    ) : (
      segment.text
    ),
  );
}
