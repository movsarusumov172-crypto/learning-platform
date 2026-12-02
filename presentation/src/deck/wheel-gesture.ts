/** Smaller pixel deltas are trackpad noise, not an intention to move. */
const WHEEL_DELTA_THRESHOLD_PX = 10;
/** A pause this long between wheel events ends one gesture, inertia included. */
const WHEEL_QUIET_MS = 220;
/** After a step, new gestures are ignored while the scene transition is still playing. */
const STEP_LOCK_MS = 450;

export type WheelDirection = -1 | 0 | 1;

export interface WheelReading {
  deltaX: number;
  deltaY: number;
  /** False when the browser reports lines or pages: any non-zero delta is then intentional. */
  isPixelDelta: boolean;
  now: number;
}

/**
 * Turns a stream of wheel events into single steps: one swipe or one burst of mouse-wheel
 * notches moves exactly one step, however long the trackpad inertia keeps firing.
 */
export function createWheelGesture() {
  let lastEventAt = Number.NEGATIVE_INFINITY;
  let lockedUntil = Number.NEGATIVE_INFINITY;
  let isGestureUsed = false;

  return function readWheel({ deltaX, deltaY, isPixelDelta, now }: WheelReading): WheelDirection {
    const isNewGesture = now - lastEventAt > WHEEL_QUIET_MS;
    lastEventAt = now;
    if (isNewGesture) isGestureUsed = false;
    if (isGestureUsed) return 0;

    if (now < lockedUntil) {
      // A gesture that started mid-transition is dropped whole, so its tail cannot fire later.
      isGestureUsed = true;
      return 0;
    }

    const delta = Math.abs(deltaY) >= Math.abs(deltaX) ? deltaY : deltaX;
    const threshold = isPixelDelta ? WHEEL_DELTA_THRESHOLD_PX : 0;
    if (Math.abs(delta) <= threshold) return 0;

    isGestureUsed = true;
    lockedUntil = now + STEP_LOCK_MS;
    return delta > 0 ? 1 : -1;
  };
}
