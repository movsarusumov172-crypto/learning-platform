import { useEffect, useState, useSyncExternalStore } from "react";

function subscribeToHash(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
}

/** `null` during the static prerender and hydration, the real hash afterwards. */
export function useLocationHash(): string | null {
  return useSyncExternalStore(
    subscribeToHash,
    () => window.location.hash,
    () => null,
  );
}

/** Replaces the hash without a new history entry, so «Back» leaves the talk in one press. */
export function replaceLocationHash(hash: string): void {
  window.location.replace(hash);
}

function subscribeToFullscreen(onChange: () => void) {
  document.addEventListener("fullscreenchange", onChange);
  return () => document.removeEventListener("fullscreenchange", onChange);
}

export function useIsFullscreen(): boolean {
  return useSyncExternalStore(
    subscribeToFullscreen,
    // Older Safari leaves the property undefined instead of null.
    () => Boolean(document.fullscreenElement),
    () => false,
  );
}

export function toggleFullscreen(): void {
  if (!document.fullscreenEnabled) {
    console.error("Полноэкранный режим недоступен в этом браузере");
    return;
  }
  const request = document.fullscreenElement
    ? document.exitFullscreen()
    : document.documentElement.requestFullscreen();
  request.catch((error: unknown) => {
    console.error("Не удалось переключить полноэкранный режим", error);
  });
}

/** True after the mouse has stayed still for `timeoutMs`; keys and the clicker do not wake it. */
export function useIsPointerIdle(timeoutMs: number): boolean {
  const [isIdle, setIsIdle] = useState(true);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    function onPointerMove() {
      setIsIdle(false);
      clearTimeout(timer);
      timer = setTimeout(() => setIsIdle(true), timeoutMs);
    }

    window.addEventListener("pointermove", onPointerMove);
    return () => {
      window.removeEventListener("pointermove", onPointerMove);
      clearTimeout(timer);
    };
  }, [timeoutMs]);

  return isIdle;
}
