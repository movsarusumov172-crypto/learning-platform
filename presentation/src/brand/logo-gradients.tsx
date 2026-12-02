/** Ids of the gradients one rendered mark uses; unique per mark (prefix from `useId`). */
export interface LogoGradientIds {
  ribbon: string;
  sun: string;
  glow: string;
}

export function logoGradientIds(prefix: string): LogoGradientIds {
  return { ribbon: `${prefix}-ribbon`, sun: `${prefix}-sun`, glow: `${prefix}-glow` };
}

/** Shared by the animated opening and the static mark, so both look the same. */
export function LogoGradients({ ids }: { ids: LogoGradientIds }) {
  return (
    <>
      <linearGradient id={ids.ribbon} x1="0" y1="1" x2="1" y2="0">
        <stop offset="0" stopColor="var(--brand-ribbon-start)" />
        <stop offset="0.55" stopColor="var(--accent)" />
        <stop offset="1" stopColor="var(--brand-ribbon-end)" />
      </linearGradient>
      <radialGradient id={ids.sun} cx="0.42" cy="0.38" r="0.65">
        <stop offset="0" stopColor="var(--brand-sun-core)" />
        <stop offset="1" stopColor="var(--brand-sun)" />
      </radialGradient>
      <radialGradient id={ids.glow}>
        <stop offset="0" stopColor="var(--brand-sun)" stopOpacity="0.55" />
        <stop offset="1" stopColor="var(--brand-sun)" stopOpacity="0" />
      </radialGradient>
    </>
  );
}
