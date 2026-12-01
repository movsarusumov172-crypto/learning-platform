"use client";

import { useEffect, useRef } from "react";

export function HeroMotion() {
  const video = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    function syncMotion() {
      if (preference.matches) video.current?.pause();
      else void video.current?.play().catch(() => undefined);
    }
    syncMotion();
    preference.addEventListener("change", syncMotion);
    return () => preference.removeEventListener("change", syncMotion);
  }, []);

  return (
    <div className="hero-motion" aria-hidden="true">
      <video
        ref={video}
        muted
        loop
        playsInline
        preload="none"
        poster="/prism-notebook.webp"
      >
        <source src="/learning-motion.mp4" type="video/mp4" />
      </video>
    </div>
  );
}
