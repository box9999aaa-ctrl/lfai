"use client";

import type { Locale } from "@lfai/i18n";
import * as React from "react";

export type Theme = "light" | "dark";

const THEME_KEY = "lfai-theme";

/** Interface language and colour theme. The theme is remembered per browser; storage may be
 *  unavailable (private mode, blocked cookies), so every access is guarded. */
export function usePreferences() {
  const [locale, setLocale] = React.useState<Locale>("ru");
  const [theme, setTheme] = React.useState<Theme>("light");

  React.useEffect(() => {
    try {
      const saved = window.localStorage.getItem(THEME_KEY);
      if (saved === "dark" || saved === "light") setTheme(saved);
    } catch {
      // keep the default theme
    }
  }, []);

  React.useEffect(() => {
    document.documentElement.lang = locale;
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
