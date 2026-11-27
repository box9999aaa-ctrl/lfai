// Проверка контраста пар токенов (WCAG 2.x). Падает, если пара ниже порога.
// Запуск: node scripts/check-contrast.mjs  (входит в lint пакета и CI)
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const css = readFileSync(join(here, "..", "tokens.css"), "utf8");

function block(selectorPattern) {
  const match = css.match(new RegExp(`${selectorPattern}\\s*\\{([\\s\\S]*?)\\n\\}`));
  if (!match) throw new Error(`Блок не найден: ${selectorPattern}`);
  const vars = {};
  for (const line of match[1].matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) vars[line[1]] = line[2].trim();
  return vars;
}

const light = block(String.raw`:root`);
const dark = { ...light, ...block(String.raw`\[data-theme="dark"\],\s*\.dark`) };

function resolve(vars, name, depth = 0) {
  let value = vars[name];
  if (value === undefined) throw new Error(`Нет токена ${name}`);
  const ref = value.match(/^var\((--[\w-]+)\)$/);
  if (ref && depth < 5) return resolve(vars, ref[1], depth + 1);
  return value;
}

function luminance(hex) {
  const h = hex.replace("#", "");
  if (!/^[0-9a-f]{6}$/i.test(h)) throw new Error(`Ожидался #rrggbb, получено ${hex}`);
  const channels = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  const [r, g, b] = channels.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function ratio(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

// [текст, фон, минимум, описание]
const TEXT = 4.5;
const UI = 3;
const PAIRS = [
  ["--text-primary", "--bg-page", TEXT],
  ["--text-primary", "--bg-surface", TEXT],
  ["--text-primary", "--bg-subtle", TEXT],
  ["--text-secondary", "--bg-page", TEXT],
  ["--text-secondary", "--bg-surface", TEXT],
  ["--text-secondary", "--bg-subtle", TEXT],
  ["--text-muted", "--bg-page", TEXT],
  ["--text-muted", "--bg-surface", TEXT],
  ["--text-muted", "--bg-subtle", TEXT],
  ["--accent-foreground", "--accent", TEXT],
  ["--accent-foreground", "--accent-hover", TEXT],
  ["--accent-text", "--bg-page", TEXT],
  ["--accent-text", "--bg-surface", TEXT],
  ["--brass-text", "--bg-page", TEXT],
  ["--brass-text", "--bg-surface", TEXT],
  ["--brass-text", "--bg-subtle", TEXT],
  ["--header-text", "--header-bg", TEXT],
  ["--brass", "--header-bg", TEXT],
  ["--status-success-text", "--status-success-bg", TEXT],
  ["--status-warning-text", "--status-warning-bg", TEXT],
  ["--status-danger-text", "--status-danger-bg", TEXT],
  ["--status-danger-text", "--bg-surface", TEXT],
  ["--status-danger-text", "--bg-page", TEXT],
  ["--focus-ring-color", "--bg-page", UI],
  ["--focus-ring-color", "--bg-surface", UI],
  ["--focus-ring-on-dark", "--header-bg", UI],
];

let failed = 0;
for (const [themeName, vars] of [["light", light], ["dark", dark]]) {
  for (const [fg, bg, min] of PAIRS) {
    const value = ratio(resolve(vars, fg), resolve(vars, bg));
    const ok = value >= min;
    if (!ok) failed += 1;
    if (!ok || process.env.VERBOSE) {
      console.log(`${ok ? "ok  " : "FAIL"} [${themeName}] ${fg} на ${bg}: ${value.toFixed(2)}:1 (нужно ≥ ${min})`);
    }
  }
}

// Дисциплина латуни: декоративная латунь не должна использоваться как цвет текста на странице
// (на светлой теме она ниже 3:1 на фоне страницы — это намеренно, только линии и орнамент).
const brassOnPage = ratio(resolve(light, "--brass"), resolve(light, "--bg-page"));
if (brassOnPage >= 4.5) {
  console.log("Предупреждение: --brass на светлой теме проходит AA; --brass-text можно упразднить.");
}

if (failed > 0) {
  console.error(`\nКонтраст: ${failed} пар(ы) ниже порога.`);
  process.exit(1);
}
console.log(`Контраст токенов: все ${PAIRS.length * 2} проверок пройдены.`);
