import { Slot } from "@radix-ui/react-slot";
import * as React from "react";

type ButtonVariant = "primary" | "secondary" | "header";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  asChild?: boolean;
  variant?: ButtonVariant;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className = "", variant = "primary", asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";

    const baseClasses =
      "inline-flex items-center justify-center gap-2 rounded-[var(--radius-control)] px-4 py-2.5 text-[14px] font-medium transition-[background-color,border-color,color,opacity] duration-[var(--duration-fast)] ease-[var(--ease-out)] disabled:cursor-not-allowed disabled:opacity-60 cursor-pointer";

    const VARIANTS: Record<ButtonVariant, string> = {
      primary:
        "bg-[var(--accent)] text-[var(--accent-foreground)] hover:bg-[var(--accent-hover)] border border-transparent",
      secondary:
        "bg-[var(--bg-surface)] text-[var(--text-primary)] border border-[var(--border-default)] hover:border-[var(--border-strong)] hover:bg-[var(--bg-subtle)]",
      /** Для тёмной полосы шапки: прозрачная, светлый текст, латунная тонкая граница. */
      header:
        "bg-transparent text-[var(--header-text)] border border-[var(--header-border)] hover:bg-[rgba(241,237,224,0.1)]",
    };
    const variantClasses = VARIANTS[variant];

    return <Comp ref={ref} className={`${baseClasses} ${variantClasses} ${className}`} {...props} />;
  },
);

Button.displayName = "Button";
