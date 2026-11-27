"use client";

import { MAXIMS, getMessages, type Locale } from "@lfai/i18n";
import * as React from "react";

/** Пауза между фразами после растворения (полный цикл 16 с + 2 с = 18 с, AGENTS.md §9). */
const GAP_MS = 2000;

/**
 * Фоновый слой с латинскими изречениями. Декор: aria-hidden, не принимает указатель.
 * Одна фраза за цикл, только transform и opacity (стили — globals.css).
 * При prefers-reduced-motion анимации нет: остаётся одна статичная фраза.
 * Смена фразы происходит по окончании CSS-анимации, поэтому на неактивной вкладке цикл стоит.
 */
export function LatinBackdrop({
  locale,
  children,
}: {
  locale: Locale;
  children: React.ReactNode;
}) {
  const [index, setIndex] = React.useState(0);
  const timer = React.useRef<number | undefined>(undefined);
  const maxim = MAXIMS[index % MAXIMS.length]!;
  const translation = getMessages(locale).backdrop.maxims[maxim.id];

  React.useEffect(() => () => window.clearTimeout(timer.current), []);

  function handleCycleEnd() {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setIndex((i) => (i + 1) % MAXIMS.length), GAP_MS);
  }

  return (
    <div data-testid="hero">
      <div className="relative overflow-hidden pb-[72px] sm:pb-[88px]">
        <div aria-hidden="true" data-testid="latin-backdrop" className="pointer-events-none absolute inset-0">
          <span
            key={maxim.id}
            data-testid="latin-phrase"
            data-text={maxim.latin}
            className="maxim-phrase"
            onAnimationEnd={handleCycleEnd}
          />
        </div>
        <div className="relative">{children}</div>
      </div>
      {/* Подпись читаема всегда (AA): без анимации прозрачности, меняется вместе с фразой */}
      <p
        aria-hidden="true"
        data-testid="latin-caption"
        className="text-[12px] leading-[1.5] text-[var(--text-muted)]"
      >
        <span className="font-display italic">{maxim.latin}</span>
        {" — "}
        <span>{translation}</span>
      </p>
    </div>
  );
}
