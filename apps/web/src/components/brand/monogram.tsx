/** Монограмма: две буквы в двойном латунном кольце. Декор (aria-hidden), буквы берутся из локализации. */
export function Monogram({ letters, size = 32 }: { letters: string; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      aria-hidden="true"
      focusable="false"
      className="shrink-0"
    >
      <circle cx="16" cy="16" r="14.5" fill="none" stroke="var(--brass)" strokeWidth="1" />
      <circle cx="16" cy="16" r="11.5" fill="none" stroke="var(--brass)" strokeWidth="0.5" />
      <text
        x="16"
        y="20.5"
        textAnchor="middle"
        fontFamily="var(--font-serif)"
        fontSize="12"
        fontWeight="700"
        fill="var(--brass)"
      >
        {letters}
      </text>
    </svg>
  );
}
