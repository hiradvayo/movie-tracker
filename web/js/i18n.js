// Languages: English and Persian (فارسی).
//
// Every visible text in the app is written in English and passed through t().
// For Persian, t() looks the English text up in the dictionary (js/fa.js); a text
// that has no translation simply stays in English, so nothing can ever go blank.
// Placeholders look like {name} and are filled from the second argument:
//     t("Open {title}", { title: "Heat" })
//
// Changing the language saves the choice and reloads the app, so every screen
// is drawn again in the new language.
import { FA } from "./fa.js";

const KEY = "lang";
export const LANGUAGES = [["en", "English"], ["fa", "فارسی"]];

function detect() {
  const saved = localStorage.getItem(KEY);
  if (saved === "en" || saved === "fa") return saved;
  return String(navigator.language || "").toLowerCase().startsWith("fa") ? "fa" : "en";
}

let lang = detect();

export const getLang = () => lang;
export const isRtl = () => lang === "fa";

/** Translate an English text, filling {placeholders}. */
export function t(text, vars) {
  let out = lang === "fa" && Object.prototype.hasOwnProperty.call(FA, text) ? FA[text] : text;
  // A Persian sentence that opens with an English word ("IMDb ...") must still read right to left.
  if (out !== text && /^[^\p{L}]*[A-Za-z]/u.test(out) && /[\u0600-\u06FF]/.test(out)) out = `\u200F${out}`;
  if (vars) out = out.replace(/\{(\w+)\}/g, (match, name) => (name in vars ? String(vars[name]) : match));
  return out;
}

/** Choose the language, remember it, and reload so everything is redrawn. */
export function setLang(next) {
  if (next !== "en" && next !== "fa") return;
  localStorage.setItem(KEY, next);
  location.reload();
}

/** Set the page's language. The layout is the same in both; only Persian text reads right to left. */
export function applyLanguage() {
  document.documentElement.lang = lang;
  document.documentElement.dir = "ltr";
  document.title = t("Movie Tracker");
}

applyLanguage();
