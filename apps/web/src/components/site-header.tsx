"use client";

import { getMessages, type Locale } from "@lfai/i18n";
import { Moon, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Theme } from "@/lib/use-preferences";

interface SiteHeaderProps {
  locale: Locale;
  onLocaleChange: (locale: Locale) => void;
  theme: Theme;
  onThemeChange: (theme: Theme) => void;
}

const LOCALES: ReadonlyArray<{ value: Locale; label: string }> = [
  { value: "ru", label: "RU" },
  { value: "kk", label: "KZ" },
];

export function SiteHeader({ locale, onLocaleChange, theme, onThemeChange }: SiteHeaderProps) {
  const t = getMessages(locale);

  return (
    <header className="border-b border-[var(--border-default)] bg-[var(--bg-surface)]">
      <div className="mx-auto flex w-full max-w-[720px] items-center justify-between gap-4 px-4 py-4 sm:px-6">
        <p className="min-w-0 truncate text-[16px] font-semibold text-[var(--text-primary)]">
          {t.brand.name}
        </p>

        <nav aria-label={t.header.navLandmark} className="flex shrink-0 items-center gap-2">
          <div
            role="group"
            aria-label={t.header.languageLabel}
            className="inline-flex rounded-[var(--radius-control)] border border-[var(--border-default)] bg-[var(--bg-subtle)] p-0.5"
          >
            {LOCALES.map((item) => (
              <button
                key={item.value}
                type="button"
                data-testid={`lang-${item.value}`}
                aria-pressed={locale === item.value}
                onClick={() => onLocaleChange(item.value)}
                className={`min-h-[36px] min-w-[44px] cursor-pointer rounded-[6px] px-2.5 py-1 text-[14px] font-medium transition-[background-color,color] duration-[var(--duration-fast)] ease-[var(--ease-out)] ${
                  locale === item.value
                    ? "border border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-primary)]"
                    : "border border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          <Button
            type="button"
            variant="secondary"
            data-testid="theme-toggle"
            aria-label={
              theme === "light" ? t.header.themeToggleToDark : t.header.themeToggleToLight
            }
            onClick={() => onThemeChange(theme === "light" ? "dark" : "light")}
            className="px-2.5 py-2"
          >
            {theme === "light" ? (
              <Moon size={20} aria-hidden="true" />
            ) : (
              <Sun size={20} aria-hidden="true" />
            )}
          </Button>
        </nav>
      </div>
    </header>
  );
}
