/**
 * Flat geometry of the «Точка роста» mark: an orange ribbon climbing to a peak and the point
 * glowing above it like the sun. Traced from the 1254 × 1254 app icon; coordinates are in
 * that image's pixels.
 */
export const LOGO = {
  /** The mark without the empty margin of the icon; the top leaves room for the sun's glow. */
  viewBox: "140 140 980 880",
  center: { x: 630, y: 620 },

  ribbonPath:
    "M 163 987 L 430 640 Q 455 608 495 608 L 680 608 L 842 410 Q 852 398 862 410 " +
    "L 1090 714 L 897 553 Q 885 543 873 556 L 765 703 Q 748 727 718 727 L 562 727 " +
    "Q 542 727 528 745 L 373 987 Z",
  /** Darker underside where the ribbon folds over itself on the left slope. */
  creasePath:
    "M 320 795 Q 420 728 640 719 L 562 727 Q 542 727 528 745 L 470 830 Q 400 790 320 795 Z",

  sun: { x: 853, y: 310, radius: 58 },

  /**
   * Centre lines the point travels while drawing the ribbon: up the slope to the peak,
   * then the far side falls into place. The climb starts below the baseline, so the ribbon
   * appears from the ground.
   */
  climbPath: "M 220 1050 L 500 668 L 715 668 L 852 452",
  descentPath: "M 852 452 L 1090 714",
  /** First point of `climbPath`. */
  climbStart: { x: 220, y: 1050 },
  /** Wide enough to cover the ribbon at its widest; the ribbon shape itself cuts the edges. */
  revealStrokeWidth: 250,
} as const;
