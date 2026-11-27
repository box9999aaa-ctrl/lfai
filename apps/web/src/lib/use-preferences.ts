"use client";

import type { Locale } from "@lfai/i18n";
import * as React from "react";

export type Theme = "light" | "dark";

const THEME_KEY = "lfai-theme";
const LOCALE_KEY = "lfai-locale";

/** Interface language and colour theme. The theme is remembered per browser; storage may be
 *  unavailable (private mode, blocked cookies), so every access is guarded. */
export function usePreferences() {
  const [locale, setLocale] = React.useState<Locale>("ru");
  const [theme, setTheme] = React.useState<Theme>("light");

  React.useEffect(() => {
    try {
      const saved = window.localStorage.getItem(THEME_KEY);
      if (saved === "dark" || saved === "light") setTheme(saved);
      const savedLocale = window.localStorage.getItem(LOCALE_KEY);
      if (savedLocale === "ru" || savedLocale === "kk") setLocale(savedLocale);
    } catch {
      // keep the defaults
    }
  }, []);

  React.useEffect(() => {
    document.documentElement.lang = locale;
    try {
      window.localStorage.setItem(LOCALE_KEY, locale);
    } catch {
      // not persisted, still applied for this visit
    }
  }, [locale]);

  React.useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    document.documentElement.classList.toggle("dark", theme === "dark");
    try {
      window.localStorage.setItem(THEME_KEY, theme);
    } catch {
      // not persisted, still applied for this visit
    }
  }, [theme]);

  return { locale, setLocale, theme, setTheme };
}
