import { useId } from "react";
import { LOGO } from "./logo-geometry";
import { logoGradientIds, LogoGradients } from "./logo-gradients";

const GLOW_RADIUS_FACTOR = 2.6;

/** The finished mark, without animation. Sized by the CSS class of the caller. */
export function LogoMark({ className }: { className: string }) {
  const ids = logoGradientIds(useId());

  return (
    <svg className={className} viewBox={LOGO.viewBox} aria-hidden="true">
      <defs>
        <LogoGradients ids={ids} />
      </defs>
      <circle
        cx={LOGO.sun.x}
        cy={LOGO.sun.y}
        r={LOGO.sun.radius * GLOW_RADIUS_FACTOR}
        fill={`url(#${ids.glow})`}
      />
      <path d={LOGO.ribbonPath} fill={`url(#${ids.ribbon})`} />
      <path d={LOGO.creasePath} fill="var(--brand-crease)" />
      <circle cx={LOGO.sun.x} cy={LOGO.sun.y} r={LOGO.sun.radius} fill={`url(#${ids.sun})`} />
    </svg>
  );
}
