"use client";

import { getMessages, type Locale } from "@lfai/i18n";
import { Moon, Sun } from "lucide-react";
import { Guilloche } from "@/components/brand/guilloche";
import { Monogram } from "@/components/brand/monogram";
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
    <header className="on-dark relative overflow-hidden border-b border-[var(--header-border)] bg-[var(--header-bg)] text-[var(--header-text)]">
      <Guilloche />
      <div className="relative mx-auto flex w-full max-w-[720px] items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <Monogram letters={t.brand.monogram} />
          <p className="font-display min-w-0 truncate text-[16px] font-semibold tracking-[0.02em]">
            {t.brand.name}
          </p>
        </div>

        <nav aria-label={t.header.navLandmark} className="flex shrink-0 items-center gap-2">
          <div
            role="group"
            aria-label={t.header.languageLabel}
            className="inline-flex rounded-[var(--radius-control)] border border-[var(--header-border)] p-0.5"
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
                    ? "border border-transparent bg-[var(--header-text)] text-[var(--header-bg)]"
                    : "border border-transparent text-[var(--header-text)] hover:bg-[rgba(241,237,224,0.1)]"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          <Button
            type="button"
            variant="header"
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
