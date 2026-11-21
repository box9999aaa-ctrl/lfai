import * as React from "react";

export interface FieldProps
  extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "id" | "name" | "aria-invalid"> {
  name: string;
  label: string;
  hint?: string;
  error?: string;
  optionalLabel?: string;
}

/** Labelled input with a hint and an inline error, wired for screen readers. */
export const Field = React.forwardRef<HTMLInputElement, FieldProps>(
  ({ name, label, hint, error, optionalLabel, className = "", ...inputProps }, ref) => {
    const id = `field-${name}`;
    const hintId = hint ? `${id}-hint` : undefined;
    const errorId = error ? `${id}-error` : undefined;
    const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;

    return (
      <div className={`space-y-1.5 ${className}`}>
        <label htmlFor={id} className="block text-[14px] font-medium text-[var(--text-primary)]">
          {label}
          {optionalLabel ? (
            <span className="ml-2 text-[12px] font-normal text-[var(--text-muted)]">
              {optionalLabel}
            </span>
          ) : null}
        </label>
        <input
          ref={ref}
          id={id}
          name={name}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          data-testid={`input-${name}`}
          className={`block min-h-[44px] w-full rounded-[var(--radius-control)] border bg-[var(--bg-surface)] px-3 py-2.5 text-[16px] text-[var(--text-primary)] tabular-nums transition-[border-color] duration-[var(--duration-fast)] ease-[var(--ease-out)] placeholder:text-[var(--text-muted)] hover:border-[var(--border-strong)] ${
            error ? "border-[var(--status-danger-text)]" : "border-[var(--border-default)]"
          }`}
          {...inputProps}
        />
        {hint ? (
          <p id={hintId} className="text-[12px] text-[var(--text-muted)]">
            {hint}
          </p>
        ) : null}
        {error ? (
          <p
            id={errorId}
            data-testid={`error-${name}`}
            className="text-[14px] font-medium text-[var(--status-danger-text)]"
          >
            {error}
          </p>
        ) : null}
      </div>
    );
  },
);

Field.displayName = "Field";
