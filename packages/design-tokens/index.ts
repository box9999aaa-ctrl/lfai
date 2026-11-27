export const DESIGN_TOKENS = {
  fontFamily: 'var(--font-sans)',
  fontFamilySerif: 'var(--font-serif)',
  typeScalePx: [12, 14, 16, 20, 28, 36] as const,
  minTextPx: 12,
  lineHeightBody: 1.5,
  lineHeightHeading: 1.2,
  gridStepPx: 8,
  fineStepPx: 4,
  contentMaxWidthPx: 720,
  radiiPx: {
    control: 8,
    card: 12,
    chip: 9999,
  },
  motionMs: {
    fast: 150,
    normal: 200,
  },
  /** Фоновый слой с изречениями (AGENTS.md §9): один цикл, секунды. */
  backdropCycleMs: {
    fadeIn: 3000,
    hold: 10000,
    fadeOut: 3000,
    /** Пауза между фразами: полный цикл 16–20 с. */
    gap: 2000,
    driftPx: 16,
  },
} as const;
