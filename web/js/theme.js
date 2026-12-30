// Light and dark appearance. "Auto" follows the phone's own setting.
import { t } from "./i18n.js";

const KEY = "theme";
const LIGHT_BAR = "#f5f3fb";
const DARK_BAR = "#151522";

export const THEMES = [["auto", t("Auto")], ["light", t("Light")], ["dark", t("Dark")]];

export function getTheme() {
  try {
    const saved = localStorage.getItem(KEY);
    return saved === "light" || saved === "dark" ? saved : "auto";
  } catch {
    return "auto";
  }
}

const media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: light)") : null;

/** Set the colors for the saved choice (called at start-up and whenever it changes). */
export function applyTheme() {
  const choice = getTheme();
  const light = choice === "light" || (choice === "auto" && !!media && media.matches);
  document.documentElement.dataset.theme = light ? "light" : "dark";

  const bar = document.querySelector('meta[name="theme-color"]');
  if (bar) bar.setAttribute("content", light ? LIGHT_BAR : DARK_BAR);
  const scheme = document.querySelector('meta[name="color-scheme"]');
  if (scheme) scheme.setAttribute("content", light ? "light" : "dark");
}

export function setTheme(value) {
  try { localStorage.setItem(KEY, value); } catch { /* the choice still applies until the app is closed */ }
  applyTheme();
}

if (media && media.addEventListener) media.addEventListener("change", applyTheme);
applyTheme();
