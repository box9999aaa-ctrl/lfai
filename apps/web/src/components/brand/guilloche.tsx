/** Гильоше: статичные тонкие волнистые линии, контраст 3–5 % (AGENTS.md §9). Только в шапке и на входе. */
const ROWS = [28, 36, 44, 52, 60];

export function Guilloche() {
  return (
    <svg
      aria-hidden="true"
      focusable="false"
      className="pointer-events-none absolute inset-0 h-full w-full"
      viewBox="0 0 390 88"
      preserveAspectRatio="none"
      style={{ opacity: "var(--guilloche-opacity)", color: "var(--guilloche-line)" }}
    >
      <g stroke="currentColor" strokeWidth="0.6" fill="none">
        {ROWS.map((y) => (
          <path
            key={y}
            d={`M-10 ${y} Q40 ${y - 24} 90 ${y} Q140 ${y + 24} 190 ${y} Q240 ${y - 24} 290 ${y} Q340 ${y + 24} 390 ${y} Q440 ${y - 24} 490 ${y}`}
          />
        ))}
      </g>
    </svg>
  );
}
