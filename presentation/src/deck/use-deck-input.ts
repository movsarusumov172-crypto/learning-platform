import { useEffect, useEffectEvent } from "react";
import { createWheelGesture } from "./wheel-gesture";

export interface DeckCommands {
  next: () => void;
  previous: () => void;
  first: () => void;
  last: () => void;
  toggleOverview: () => void;
  toggleNotes: () => void;
  toggleFullscreen: () => void;
  closePanels: () => void;
}

/** Clickers send PageDown / PageUp, so they work like the arrows. */
const NEXT_KEYS = new Set(["ArrowRight", "ArrowDown", "PageDown"]);
const PREVIOUS_KEYS = new Set(["ArrowLeft", "ArrowUp", "PageUp", "Backspace"]);
const SWIPE_MIN_DISTANCE_PX = 50;

/** Enter and Space on a focused button must press the button, not change the step. */
function isInteractiveTarget(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && target.closest("button, a, input, textarea") !== null;
}

function navigationCommandForKey(
  event: KeyboardEvent,
  commands: DeckCommands,
): (() => void) | null {
  if (NEXT_KEYS.has(event.key)) return commands.next;
  if (PREVIOUS_KEYS.has(event.key)) return commands.previous;
  if (event.key === "Home") return commands.first;
  if (event.key === "End") return commands.last;

  const isActivationKey = event.key === " " || event.key === "Enter";
  if (isActivationKey && !isInteractiveTarget(event.target)) {
    return event.shiftKey ? commands.previous : commands.next;
  }
  return null;
}

/** `code` names the physical key, so the shortcuts also work in the Russian layout. */
function panelCommandForKey(event: KeyboardEvent, commands: DeckCommands): (() => void) | null {
  switch (event.code) {
    case "KeyO":
      return commands.toggleOverview;
    case "KeyN":
      return commands.toggleNotes;
    case "KeyF":
      return commands.toggleFullscreen;
    case "Escape":
      return commands.closePanels;
    default:
      return null;
  }
}

/**
 * Keyboard, clicker, mouse wheel, trackpad and touch all end in the same commands.
 * While the overview is open only the panel keys work, so the wheel cannot move the talk.
 */
export function useDeckInput(commands: DeckCommands, isNavigationEnabled: boolean): void {
  const handleKeyDown = useEffectEvent((event: KeyboardEvent) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    // A held arrow must not race through a whole choreography.
    if (event.repeat) return;
    const navigationCommand = isNavigationEnabled ? navigationCommandForKey(event, commands) : null;
    const command = panelCommandForKey(event, commands) ?? navigationCommand;
    if (!command) return;

    event.preventDefault();
    command();
  });

  const handleWheelStep = useEffectEvent((direction: number) => {
    if (!isNavigationEnabled) return;
    if (direction > 0) commands.next();
    if (direction < 0) commands.previous();
  });

  useEffect(() => {
    const readWheel = createWheelGesture();
    let touchStart: { x: number; y: number } | null = null;

    function onWheel(event: WheelEvent) {
      // Ctrl+wheel and trackpad pinch are browser zoom, not a step.
      if (event.ctrlKey) return;
      // Inside the overview the grid scrolls normally.
      const isInScrollableArea =
        event.target instanceof Element && event.target.closest("[data-scrollable]") !== null;
      if (isInScrollableArea) return;

      event.preventDefault();
      handleWheelStep(
        readWheel({
          deltaX: event.deltaX,
          deltaY: event.deltaY,
          isPixelDelta: event.deltaMode === WheelEvent.DOM_DELTA_PIXEL,
          now: event.timeStamp,
        }),
      );
    }

    function onTouchStart(event: TouchEvent) {
      const touch = event.touches[0];
      touchStart = { x: touch.clientX, y: touch.clientY };
    }

    function onTouchEnd(event: TouchEvent) {
      if (!touchStart) return;
      const touch = event.changedTouches[0];
      const deltaX = touchStart.x - touch.clientX;
      const deltaY = touchStart.y - touch.clientY;
      touchStart = null;

      const delta = Math.abs(deltaY) >= Math.abs(deltaX) ? deltaY : deltaX;
      if (Math.abs(delta) < SWIPE_MIN_DISTANCE_PX) return;
      handleWheelStep(delta > 0 ? 1 : -1);
    }

    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("wheel", onWheel, { passive: false });
    window.addEventListener("touchstart", onTouchStart, { passive: true });
    window.addEventListener("touchend", onTouchEnd);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("wheel", onWheel);
      window.removeEventListener("touchstart", onTouchStart);
      window.removeEventListener("touchend", onTouchEnd);
    };
  }, []);
}
