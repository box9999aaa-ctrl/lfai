import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const messagesDir = path.resolve(__dirname, "..", "messages");

const ru = JSON.parse(fs.readFileSync(path.join(messagesDir, "ru.json"), "utf8"));
const kk = JSON.parse(fs.readFileSync(path.join(messagesDir, "kk.json"), "utf8"));

function flattenKeys(obj, prefix = "") {
  const keys = new Map();
  for (const [k, v] of Object.entries(obj)) {
    const next = prefix ? `${prefix}.${k}` : k;
    if (v !== null && typeof v === "object" && !Array.isArray(v)) {
      for (const [subK, subV] of flattenKeys(v, next)) {
        keys.set(subK, subV);
      }
    } else {
      keys.set(next, v);
    }
  }
  return keys;
}

const ruMap = flattenKeys(ru);
const kkMap = flattenKeys(kk);

let hasError = false;

for (const [key, val] of ruMap) {
  if (!kkMap.has(key)) {
    console.error(`Missing key in kk.json: ${key}`);
    hasError = true;
  }
  if (typeof val !== "string" || val.trim() === "") {
    console.error(`Empty value in ru.json: ${key}`);
    hasError = true;
  }
}

for (const [key, val] of kkMap) {
  if (!ruMap.has(key)) {
    console.error(`Missing key in ru.json: ${key}`);
    hasError = true;
  }
  if (typeof val !== "string" || val.trim() === "") {
    console.error(`Empty value in kk.json: ${key}`);
    hasError = true;
  }
}

if (hasError) {
  process.exit(1);
}

console.log(`i18n check passed (${ruMap.size} keys matched between ru.json and kk.json).`);
