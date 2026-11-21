export const DESIGN_TOKENS = {
  fontFamily: 'var(--font-sans)',
  typeScalePx: [12, 14, 16, 20, 28, 36] as const,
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
} as const;
