import type { IconName } from "@/icons/icon-names";

export type { IconName };

/** What the speaker says while one reveal step is on screen. */
export interface SceneStep {
  notes: string;
}

/**
 * Colours carry meaning, so use them only where the meaning is there:
 * error — mistake, hint — help, success — accepted result, growth — our violet point.
 */
export type Tone = "error" | "hint" | "success" | "growth";

/** A word or phrase of a heading painted in a tone: `{ text: "Ошибка", tone: "error" }`. */
export interface Highlight {
  text: string;
  tone: Tone;
}

interface SceneBase {
  /** Stable id used in the address bar: `#point/2`. Latin letters, digits and dashes. */
  id: string;
  /** Hidden scenes stay in the file but are skipped in the talk and the overview. */
  enabled: boolean;
  /** Short name for the overview and the speaker notes. */
  title: string;
}

/** Opening: the point draws the logo. The choreography has a fixed number of steps. */
export interface PointSceneContent extends SceneBase {
  kind: "point";
  brandName: string;
  tagline: string;
  steps: SceneStep[];
}

export interface StatementLine extends SceneStep {
  text: string;
}

export interface SceneImage {
  /** Path inside `public/`, for example `/brand/mentor-panda.webp`. */
  src: string;
  alt: string;
}

/** Large lines that appear one per step; earlier lines dim so the eye stays on the new one. */
export interface StatementSceneContent extends SceneBase {
  kind: "statement";
  kicker: string;
  lines: StatementLine[];
  image?: SceneImage;
}

export interface ListItem extends SceneStep {
  title: string;
  text: string;
  /** Shown after the title. */
  icon?: IconName;
}

/** A heading and up to five columns that appear one per step. */
export interface ListSceneContent extends SceneBase {
  kind: "list";
  kicker: string;
  heading: string;
  headingHighlights?: Highlight[];
  items: ListItem[];
}

export interface FlowNode extends SceneStep {
  label: string;
  caption: string;
  /** Shown after the label. */
  icon?: IconName;
  /** Paints the label, its point and the line leading to it. Without a tone: white. */
  tone?: Tone;
}

/** A line of points: the point travels to the next node on every step. */
export interface FlowSceneContent extends SceneBase {
  kind: "flow";
  kicker: string;
  heading: string;
  headingHighlights?: Highlight[];
  nodes: FlowNode[];
  /** Shown together with the last node. */
  footnote?: string;
}

/** Closing: the logo, the name and one message. */
export interface FinaleSceneContent extends SceneBase {
  kind: "finale";
  brandName: string;
  message: string;
  /** Decorative photo on the right, path inside `public/`. */
  backdrop?: string;
  steps: SceneStep[];
}

/** A scene that is not built yet, openly marked so the whole talk can be rehearsed. */
export interface DraftSceneContent extends SceneBase {
  kind: "draft";
  summary: string;
  steps: SceneStep[];
}

export type SceneContent =
  | PointSceneContent
  | StatementSceneContent
  | ListSceneContent
  | FlowSceneContent
  | FinaleSceneContent
  | DraftSceneContent;

export type SceneKind = SceneContent["kind"];
