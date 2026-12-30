// The welcome tour: a few short cards the first time the app is opened.
// It can be opened again from the Help screen.
import { h } from "./util.js";
import { t, getLang, setLang, LANGUAGES } from "./i18n.js";

const KEY = "tourSeen";

const STEPS = [
  ["🎬", t("Welcome to Movie Tracker"), t("Keep every movie and series you have watched, or want to watch, in one place.")],
  ["➕", t("Add a movie"), t("Tap +, type the name and press Fill from OMDb. The poster and details are filled in for you.")],
  ["🏷", t("Keep it organised"), t("Mark it Saw, Watching, Later or Dropped, rate it with half stars, and add tags such as Weekend to make your own lists.")],
  ["🎲", t("Find something fast"), t("Search, filter by list, or tap the dice and let the app pick something from your Later list.")],
  ["✨", t("Look back"), t("The Stats tab has your Year in review. Language and light or dark theme are on the Profile screen, together with the full guide.")],
];

export function maybeShowTour() {
  if (localStorage.getItem(KEY) !== "1") showTour();
}

export function showTour() {
  if (document.querySelector(".tour")) return;
  let step = 0;
  const box = h("div", { class: "dialog tour-box", role: "dialog", "aria-modal": "true" });
  const layer = h("div", { class: "overlay tour" }, box);

  function close() {
    localStorage.setItem(KEY, "1");
    layer.remove();
  }

  function button(label, kind, action) {
    return h("button", { type: "button", class: `btn ${kind}`, onclick: action }, label);
  }

  function draw() {
    const [icon, title, text] = STEPS[step];
    const last = step === STEPS.length - 1;

    box.replaceChildren(
      // the very first card can switch language, so nobody has to guess their way to Profile
      step === 0 ? h("div", { class: "tour-lang" }, LANGUAGES.map(([code, name]) =>
        h("button", { type: "button", class: code === getLang() ? "on" : "", lang: code, onclick: () => { if (code !== getLang()) setLang(code); } }, name))) : "",
      h("div", { class: "tour-icon", "aria-hidden": "true" }, icon),
      h("h2", {}, title),
      h("p", {}, text),
      h("div", { class: "tour-dots", "aria-hidden": "true" }, STEPS.map((_, index) => h("i", { class: index === step ? "on" : "" }))),
      h("div", { class: "dialog-actions" },
        step === 0 ? button(t("Skip"), "", close) : button(t("Back"), "", () => { step -= 1; draw(); }),
        button(last ? t("Start") : t("Next"), "primary", () => { if (last) close(); else { step += 1; draw(); } }))
    );
  }

  draw();
  document.body.append(layer);
  requestAnimationFrame(() => layer.classList.add("show"));
}
