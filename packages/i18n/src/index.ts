import kkMessages from "../messages/kk.json" with { type: "json" };
import ruMessages from "../messages/ru.json" with { type: "json" };

export { MAXIMS, type MaximId } from "./maxims";

export type Locale = "ru" | "kk";
export type Messages = typeof ruMessages;

export const SUPPORTED_LOCALES: readonly Locale[] = ["ru", "kk"] as const;

export const MESSAGES: Record<Locale, Messages> = {
  ru: ruMessages,
  kk: kkMessages,
};

export function getMessages(locale: Locale): Messages {
  return MESSAGES[locale];
}

export function formatKzt(amount: number): string {
  const rounded = Math.round(amount * 100) / 100;
  const [intPart, decPart] = rounded.toFixed(rounded % 1 === 0 ? 0 : 2).split(".");
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return decPart ? `${grouped},${decPart} ₸` : `${grouped} ₸`;
}

export function formatDateDdMmYyyy(isoDate: string): string {
  const dateOnly = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate);
  if (dateOnly) {
    return `${dateOnly[3]}.${dateOnly[2]}.${dateOnly[1]}`;
  }
  const date = new Date(isoDate);
  if (Number.isNaN(date.getTime())) {
    return "—";
  }
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Almaty",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).formatToParts(date);
  const map = Object.fromEntries(parts.map((p) => [p.type, p.value]));
  return `${map.day}.${map.month}.${map.year}`;
}
