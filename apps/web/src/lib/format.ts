import type { Locale } from "@lfai/i18n";

/**
 * Format a decimal string from the API as tenge: spaces between digit groups, comma as the
 * decimal separator, "₸" after the number, decimals shown only when not a whole amount.
 * Works on the string so no precision is lost to floating point.
 */
export function formatTenge(decimal: string): string {
  const match = /^(-?)(\d+)(?:\.(\d+))?$/.exec(decimal.trim());
  if (!match) return "—";
  const [, sign, intPart, fraction = ""] = match;
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  const trimmed = fraction.replace(/0+$/, "");
  const fractionOut = trimmed === "" ? "" : fraction.padEnd(2, "0").slice(0, 2);
  return `${sign}${grouped}${fractionOut ? `,${fractionOut}` : ""} ₸`;
}

/** Percentage from the API ("3.00" -> "3 %"), no trailing zeros. */
export function formatPercent(decimal: string): string {
  const match = /^(\d+)(?:\.(\d+))?$/.exec(decimal.trim());
  if (!match) return "—";
  const fraction = (match[2] ?? "").replace(/0+$/, "");
  return `${match[1]}${fraction ? `,${fraction}` : ""} %`;
}

const RU_DAYS = new Intl.PluralRules("ru");

/** "1 календарный день", "2 календарных дня", "5 календарных дней" / Kazakh has no plural. */
export function formatCalendarDays(locale: Locale, days: number): string {
  if (locale === "kk") return `${days} күнтізбелік күн`;
  const form = RU_DAYS.select(days);
  const noun =
    form === "one" ? "календарный день" : form === "few" ? "календарных дня" : "календарных дней";
  return `${days} ${noun}`;
}

/** Fill {placeholders} in a localized message. */
export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, key: string) => String(values[key] ?? ""));
}

/** "27.11.2026, 14:05" in Kazakhstan time, from an ISO timestamp. */
export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Almaty",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(date);
  const m = Object.fromEntries(parts.map((p) => [p.type, p.value]));
  return `${m.day}.${m.month}.${m.year}, ${m.hour}:${m.minute}`;
}
