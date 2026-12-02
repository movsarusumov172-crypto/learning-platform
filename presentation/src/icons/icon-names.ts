/**
 * Every symbol in `public/icons/sprite.svg` (Lucide 1.85.0). A name that is not here is a
 * type error in presentation.ts; a test checks that the sprite really has each symbol.
 */
export const ICON_NAMES = [
  "maximize",
  "minimize",
  "layout-grid",
  "notebook-pen",
  "x",
  "code-xml",
  "languages",
  "brain-circuit",
  "book-open",
  "ellipsis",
  "search",
  "target",
  "map",
  "layers",
  "circle-check",
  "trending-up",
  "monitor",
  "server",
  "cpu",
  "sparkles",
  "file-text",
  "file-code",
  "square-terminal",
  "list-checks",
  "circle-x",
  "lightbulb",
  "rotate-ccw",
  "sprout",
  "gauge",
  "play",
  "keyboard",
  "shield-check",
  "timer",
] as const;

export type IconName = (typeof ICON_NAMES)[number];
